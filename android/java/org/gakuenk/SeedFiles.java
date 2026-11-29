package org.gakuenk;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.util.ArrayList;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.function.LongConsumer;

final class SeedFiles {
    interface Assets { InputStream open(String path) throws IOException; }

    // ponytail: fixed 4 copy workers; raise only if faster flash shows scaling.
    private static final int WORKERS = 4;

    // ponytail: one process-wide installer lock; use a retained installer if progress must survive activity recreation.
    static synchronized void install(InputStream manifest, File directory, Assets assets, LongConsumer progress) throws IOException {
        Path root = directory.getCanonicalFile().toPath();
        Files.createDirectories(root);
        ArrayList<String[]> jobs = new ArrayList<>();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(manifest, StandardCharsets.UTF_8))) {
            for (String line; (line = reader.readLine()) != null;) {
                String[] fields = line.split("\t", -1);
                if (fields.length != 3 || !fields[0].matches("(?:fs|runtime)/[A-Za-z0-9_./ -]+") ||
                    fields[0].contains("..") || !fields[2].matches("[0-9a-f]{64}")) throw new IOException("Invalid data manifest");
                long expected;
                try { expected = Long.parseLong(fields[1]); }
                catch (NumberFormatException e) { throw new IOException("Invalid data size", e); }
                if (expected < 0) throw new IOException("Invalid data size");
                Path target = root.resolve(fields[0]).normalize();
                if (!target.startsWith(root)) throw new IOException("Data path escapes application storage");
                for (Path p = target; !p.equals(root); p = p.getParent()) {
                    if (Files.isSymbolicLink(p)) throw new IOException("Linked data path: " + fields[0]);
                }
                jobs.add(new String[]{fields[0], fields[1], fields[2]});
            }
        }
        AtomicLong written = new AtomicLong();
        AtomicReference<IOException> failure = new AtomicReference<>();
        ExecutorService pool = Executors.newFixedThreadPool(WORKERS);
        for (String[] job : jobs) {
            pool.execute(() -> {
                if (failure.get() != null) return;
                try { copyOne(root, job, assets, written, progress); }
                catch (IOException e) { failure.compareAndSet(null, e); }
            });
        }
        pool.shutdown();
        try {
            while (!pool.awaitTermination(1, TimeUnit.HOURS)) { /* until done */ }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IOException(e);
        }
        if (failure.get() != null) throw failure.get();
    }

    private static void copyOne(Path root, String[] job, Assets assets, AtomicLong written, LongConsumer progress) throws IOException {
        long expected = Long.parseLong(job[1]);
        Path target = root.resolve(job[0]).normalize();
        if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
            if (!Files.isRegularFile(target, LinkOption.NOFOLLOW_LINKS)) throw new IOException("File conflict: " + job[0]);
            return;
        }
        Files.createDirectories(target.getParent());
        Path temporary = Files.createTempFile(target.getParent(), ".gk-seed-", ".tmp");
        try {
            MessageDigest hash;
            try { hash = MessageDigest.getInstance("SHA-256"); }
            catch (NoSuchAlgorithmException e) { throw new IOException(e); }
            byte[] buffer = new byte[1024 * 1024];
            long size = 0;
            try (InputStream input = assets.open("seed/" + job[0]);
                 OutputStream output = Files.newOutputStream(temporary)) {
                for (int n; (n = input.read(buffer)) != -1;) {
                    size += n;
                    if (size > expected) throw new IOException("Data size mismatch: " + job[0]);
                    hash.update(buffer, 0, n); output.write(buffer, 0, n);
                    progress.accept(written.addAndGet(n));
                }
            }
            StringBuilder actual = new StringBuilder();
            for (byte b : hash.digest()) actual.append(String.format("%02x", b & 255));
            if (size != expected || !actual.toString().equals(job[2])) throw new IOException("Data integrity mismatch: " + job[0]);
            // No replacement: an existing file always belongs to the player.
            Files.move(temporary, target);
        } finally { Files.deleteIfExists(temporary); }
    }
}

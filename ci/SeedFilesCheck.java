package org.gakuenk;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;

public final class SeedFilesCheck {
    static String manifest(String name, byte[] bytes) throws Exception {
        StringBuilder hash = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(bytes)) hash.append(String.format("%02x", b & 255));
        return name + "\t" + bytes.length + "\t" + hash + "\n";
    }
    static void install(Path root, String manifest, byte[] data) throws Exception {
        SeedFiles.install(new ByteArrayInputStream(manifest.getBytes(StandardCharsets.UTF_8)), root.toFile(),
            name -> new ByteArrayInputStream(data), count -> {});
    }
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("gk-seed-check-");
        byte[] data = "game data".getBytes(StandardCharsets.UTF_8);
        String entry = manifest("fs/ux0/app/PCSG00654/game.bin", data);
        install(root, entry, data);
        Path game = root.resolve("fs/ux0/app/PCSG00654/game.bin");
        if (!java.util.Arrays.equals(Files.readAllBytes(game), data)) throw new AssertionError("first copy");
        Files.write(game, new byte[]{42});
        install(root, entry, data);
        if (Files.readAllBytes(game)[0] != 42) throw new AssertionError("existing file overwritten");
        Path save = root.resolve("fs/ux0/user/00/savedata/PCSG00654/save.dat");
        Files.createDirectories(save.getParent()); Files.write(save, data);
        try { install(root, manifest("fs/../escape", data), data); throw new AssertionError("traversal accepted"); }
        catch (IOException expected) {}
        try { install(root, manifest("runtime/test", data), new byte[]{0}); throw new AssertionError("bad data accepted"); }
        catch (IOException expected) {}
        if (Files.exists(root.resolve("runtime/test"))) throw new AssertionError("partial file survived");
        install(root, manifest("runtime/test", data), data);
        if (!java.util.Arrays.equals(Files.readAllBytes(save), data)) throw new AssertionError("save modified");
        try (java.util.stream.Stream<Path> paths = Files.walk(root)) {
            if (paths.anyMatch(p -> p.getFileName().toString().startsWith(".gk-seed-"))) throw new AssertionError("temporary file survived");
        }
        try (java.util.stream.Stream<Path> paths = Files.walk(root)) {
            for (Path p : (Iterable<Path>) paths.sorted(java.util.Comparator.reverseOrder())::iterator) Files.delete(p);
        }
        System.out.println("PASS first install, existing files and saves preserved, traversal rejected, corrupt copy cleaned, retry succeeds");
    }
}

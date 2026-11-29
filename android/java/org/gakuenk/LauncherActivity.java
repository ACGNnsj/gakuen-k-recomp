package org.gakuenk;

import android.app.Activity;
import android.os.Bundle;
import android.os.SystemClock;
import android.content.Intent;
import android.view.Gravity;
import android.view.WindowManager;
import android.widget.*;

public final class LauncherActivity extends Activity {
    private TextView status;
    private Button retry;
    private volatile boolean closed;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL); layout.setGravity(Gravity.CENTER);
        status = new TextView(this); status.setTextSize(20); status.setGravity(Gravity.CENTER);
        layout.addView(status);
        retry = new Button(this); retry.setText("重试"); retry.setVisibility(android.view.View.GONE);
        retry.setOnClickListener(view -> prepare()); layout.addView(retry);
        setContentView(layout); prepare();
    }

    private void prepare() {
        retry.setVisibility(android.view.View.GONE);
        status.setText("正在准备游戏数据，首次启动需要一些时间…");
        new Thread(() -> {
            try {
                long[] lastUpdate = {0};
                SeedFiles.install(getAssets().open("seed-manifest.tsv"), getFilesDir(),
                    path -> getAssets().open(path), bytes -> {
                        long now = SystemClock.uptimeMillis();
                        if (now - lastUpdate[0] < 150) return;
                        lastUpdate[0] = now;
                        runOnUiThread(() -> { if (!closed) status.setText("正在准备游戏数据… " + bytes / (1024 * 1024) + " MB"); });
                    });
                runOnUiThread(() -> {
                    if (closed) return;
                    startActivity(new Intent(this, GameActivity.class)); finish();
                });
            } catch (Exception error) {
                android.util.Log.e("GakuenK", "Data preparation failed", error);
                runOnUiThread(() -> {
                    if (closed) return;
                    status.setText("数据准备未完成。请检查剩余空间后重试；已有存档会保留。\n" + error.getMessage());
                    retry.setVisibility(android.view.View.VISIBLE);
                });
            }
        }, "gakuen-k-install").start();
    }
    @Override public void onDestroy() { closed = true; super.onDestroy(); }
}

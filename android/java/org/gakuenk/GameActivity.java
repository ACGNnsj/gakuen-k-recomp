package org.gakuenk;

import org.libsdl.app.SDLActivity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.*;
import android.widget.*;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;

public final class GameActivity extends SDLActivity {
    private final HashSet<Integer> held = new HashSet<>();
    private final ArrayList<Button> overlay = new ArrayList<>();
    private final Map<Button, String> buttonId = new HashMap<>();
    private final Map<Button, Integer> buttonKey = new HashMap<>();
    private SharedPreferences prefs;
    private boolean editMode = false;
    private Button hide;
    private final Handler handler = new Handler(Looper.getMainLooper());

    private static final String[] IDS = {"up", "down", "left", "right", "tri", "cir", "crs", "sq", "l", "r", "sel", "start"};
    private static final String[] NAMES = {"↑", "↓", "←", "→", "△", "○", "×", "□", "L", "R", "选择", "开始"};
    private static final String[] VITANAMES = {"上", "下", "左", "右", "△", "○", "×", "□", "L", "R", "SELECT", "START"};
    private static final int[] KEYS = {KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_DPAD_RIGHT, KeyEvent.KEYCODE_V, KeyEvent.KEYCODE_C, KeyEvent.KEYCODE_X, KeyEvent.KEYCODE_Z, KeyEvent.KEYCODE_Q, KeyEvent.KEYCODE_E, KeyEvent.KEYCODE_SHIFT_RIGHT, KeyEvent.KEYCODE_ENTER};
    private static final int[] GRAV = {0, 0, 0, 0, 1, 1, 1, 1, 2, 3, 4, 4};
    private static final int[] DEF_X = {64, 12, 64, 116, 64, 12, 64, 116, 12, 12, -46, 46};
    private static final int[] DEF_Y = {112, 60, 8, 60, 112, 60, 8, 60, 8, 8, 8, 8};

    @Override protected String[] getLibraries() { return new String[]{"c++_shared", "SDL3", "gakuen-k"}; }

    private int gravityOf(int g) {
        switch (g) {
            case 1: return Gravity.RIGHT | Gravity.BOTTOM;
            case 2: return Gravity.LEFT | Gravity.TOP;
            case 3: return Gravity.RIGHT | Gravity.TOP;
            case 4: return Gravity.CENTER_HORIZONTAL | Gravity.BOTTOM;
            default: return Gravity.LEFT | Gravity.BOTTOM;
        }
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (mLayout == null) return;
        prefs = getSharedPreferences("gakuenk_controls", MODE_PRIVATE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        FrameLayout controls = new FrameLayout(this);
        controls.setClipChildren(false);
        mLayout.addView(controls, new android.widget.RelativeLayout.LayoutParams(-1, -1));
        for (int i = 0; i < IDS.length; i++) addControl(controls, i);
        hide = new Button(this);
        hide.setText("－"); hide.setTextSize(14);
        hide.setContentDescription("隐藏按钮");
        hide.setPadding(0, 0, 0, 0); hide.setMinWidth(0); hide.setMinHeight(0); hide.setAlpha(0.65f);
        FrameLayout.LayoutParams hp = new FrameLayout.LayoutParams(dp(44), dp(30), Gravity.TOP | Gravity.CENTER_HORIZONTAL);
        hp.topMargin = dp(48); // below the status bar touch zone
        hide.setOnClickListener(view -> {
            boolean anyVisible = false;
            for (Button b : overlay) if (b.getVisibility() == View.VISIBLE) { anyVisible = true; break; }
            for (Button b : overlay) b.setVisibility(anyVisible ? View.GONE : View.VISIBLE);
            if (!editMode) { hide.setText(anyVisible ? "＋" : "－"); hide.setContentDescription(anyVisible ? "显示按钮" : "隐藏按钮"); }
        });
        hide.setOnLongClickListener(view -> { setEditMode(!editMode); return true; });
        controls.addView(hide, hp);
    }

    private void setEditMode(boolean on) {
        editMode = on;
        if (on) for (Button b : overlay) b.setVisibility(View.VISIBLE);
        hide.setText(on ? "✎" : "－");
        hide.setContentDescription(on ? "改键模式开" : "隐藏按钮");
        android.widget.Toast.makeText(this, on ? "编辑模式：拖动换位置长按换键" : "编辑模式关", android.widget.Toast.LENGTH_SHORT).show();
    }

    private void addControl(FrameLayout parent, int i) {
        String id = IDS[i];
        Button button = new Button(this);
        button.setText(prefs.getString("text_" + id, NAMES[i]));
        button.setTextSize(16);
        button.setContentDescription(prefs.getString("desc_" + id, VITANAMES[i]));
        button.setPadding(0, 0, 0, 0); button.setMinWidth(0); button.setMinHeight(0); button.setAlpha(0.65f);
        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(dp(50), dp(48), gravityOf(GRAV[i]));
        int x = prefs.getInt("mx_" + id, Integer.MIN_VALUE);
        if (x == Integer.MIN_VALUE) {
            int dx = DEF_X[i], dy = DEF_Y[i];
            if ((gravityOf(GRAV[i]) & Gravity.HORIZONTAL_GRAVITY_MASK) == Gravity.RIGHT) params.rightMargin = dp(dx);
            else if ((gravityOf(GRAV[i]) & Gravity.HORIZONTAL_GRAVITY_MASK) == Gravity.CENTER_HORIZONTAL && dx < 0) params.rightMargin = dp(-dx);
            else params.leftMargin = dp(dx);
            if ((gravityOf(GRAV[i]) & Gravity.VERTICAL_GRAVITY_MASK) == Gravity.TOP) params.topMargin = dp(dy);
            else params.bottomMargin = dp(dy);
        } else {
            params.leftMargin = x; params.topMargin = prefs.getInt("my_" + id, 0);
            params.rightMargin = prefs.getInt("mr_" + id, 0); params.bottomMargin = prefs.getInt("mb_" + id, 0);
        }
        buttonId.put(button, id);
        buttonKey.put(button, prefs.getInt("key_" + id, KEYS[i]));
        final boolean[] touchClick = {false};
        final boolean[] grabbed = {false};
        final boolean[] moved = {false};
        final int[] last = {0, 0};
        final Runnable remapHold = new Runnable() {
            @Override public void run() { if (editMode && grabbed[0] && !moved[0]) openRemap(button); }
        };
        button.setOnTouchListener((view, event) -> {
            switch (event.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    last[0] = (int) event.getRawX(); last[1] = (int) event.getRawY();
                    grabbed[0] = editMode;
                    moved[0] = false;
                    if (editMode) {
                        button.setAlpha(1.0f);
                        button.bringToFront();
                        hide.bringToFront();
                        handler.postDelayed(remapHold, 600);
                    } else if (held.add(buttonKey.get(button))) {
                        onNativeKeyDown(buttonKey.get(button));
                    }
                    button.setPressed(true); return true;
                case MotionEvent.ACTION_MOVE:
                    if (grabbed[0]) {
                        int nx = (int) event.getRawX(), ny = (int) event.getRawY();
                        if (Math.abs(nx - last[0]) + Math.abs(ny - last[1]) > 8) {
                            moved[0] = true;
                            handler.removeCallbacks(remapHold);
                            FrameLayout.LayoutParams p = (FrameLayout.LayoutParams) button.getLayoutParams();
                            p.leftMargin += nx - last[0]; p.topMargin += ny - last[1];
                            p.rightMargin -= nx - last[0]; p.bottomMargin -= ny - last[1];
                            button.setLayoutParams(p);
                            last[0] = nx; last[1] = ny;
                        }
                    }
                    return true;
                case MotionEvent.ACTION_UP:
                    handler.removeCallbacks(remapHold);
                    button.setPressed(false);
                    if (grabbed[0]) {
                        grabbed[0] = false;
                        button.setAlpha(0.65f);
                        if (moved[0]) {
                            FrameLayout.LayoutParams p = (FrameLayout.LayoutParams) button.getLayoutParams();
                            prefs.edit().putInt("mx_" + buttonId.get(button), p.leftMargin).putInt("my_" + buttonId.get(button), p.topMargin).putInt("mr_" + buttonId.get(button), p.rightMargin).putInt("mb_" + buttonId.get(button), p.bottomMargin).apply();
                        }
                    } else {
                        release(buttonKey.get(button));
                        touchClick[0] = true; button.performClick(); touchClick[0] = false;
                    }
                    return true;
                case MotionEvent.ACTION_CANCEL:
                    handler.removeCallbacks(remapHold);
                    grabbed[0] = false;
                    button.setAlpha(0.65f);
                    release(buttonKey.get(button));
                    button.setPressed(false); return true;
                default: return true;
            }
        });
        button.setOnClickListener(view -> {
            if (!touchClick[0]) { int key = buttonKey.get(button); onNativeKeyDown(key); onNativeKeyUp(key); }
        });
        parent.addView(button, params);
        overlay.add(button);
    }

    private void openRemap(Button button) {
        String id = buttonId.get(button);
        int cur = buttonKey.get(button);
        int checked = 0;
        for (int i = 0; i < KEYS.length; i++) if (KEYS[i] == cur) checked = i;
        new AlertDialog.Builder(this).setTitle("改键").setSingleChoiceItems(VITANAMES, checked, (dialog, which) -> {
            buttonKey.put(button, KEYS[which]);
            button.setText(NAMES[which]);
            button.setContentDescription(VITANAMES[which]);
            prefs.edit().putInt("key_" + id, KEYS[which]).putString("text_" + id, NAMES[which]).putString("desc_" + id, VITANAMES[which]).apply();
            dialog.dismiss();
        }).setNegativeButton("取消", null).show();
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private void release(int key) { if (held.remove(key)) onNativeKeyUp(key); }
    @Override protected void onPause() {
        handler.removeCallbacksAndMessages(null);
        for (int key : new HashSet<>(held)) release(key);
        super.onPause();
    }
}

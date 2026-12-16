package org.mashal.tablet;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.text.InputType;
import android.widget.EditText;
import android.widget.Toast;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.mashal.tablet.core.AdminPin;

/** The operator's way out of the kiosk: five taps in the top corner, then the PIN. */
final class AdminGate {
    interface Unlocked {
        void run();
    }

    private static final int MAX_TRIES = 5;
    private static final long WAIT_MS = 60_000;
    private static int tries;
    private static long blockedUntil;
    private static final ExecutorService IO = Executors.newSingleThreadExecutor();

    private AdminGate() {}

    static void ask(Activity a, Prefs prefs, Unlocked then) {
        if (SystemClock.elapsedRealtime() < blockedUntil) {
            Toast.makeText(a, R.string.too_many, Toast.LENGTH_LONG).show();
            return;
        }
        EditText pin = new EditText(a);
        pin.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_VARIATION_PASSWORD);
        pin.setHint(R.string.pin_hint);
        new AlertDialog.Builder(a)
                .setTitle(R.string.admin_pin_title)
                .setView(pin)
                .setNegativeButton(R.string.cancel, null)
                .setPositiveButton(R.string.ok, (d, w) -> check(a, prefs, pin.getText().toString(), then))
                .show();
    }

    private static void check(Activity a, Prefs prefs, String pin, Unlocked then) {
        Handler main = new Handler(Looper.getMainLooper());
        String stored = prefs.pinHash();
        IO.execute(() -> {
            boolean ok = AdminPin.verify(pin, stored); // slow on purpose: off the main thread
            main.post(() -> {
                if (a.isFinishing()) return;
                if (ok) {
                    tries = 0;
                    then.run();
                } else if (++tries >= MAX_TRIES) {
                    tries = 0;
                    blockedUntil = SystemClock.elapsedRealtime() + WAIT_MS;
                    Toast.makeText(a, R.string.too_many, Toast.LENGTH_LONG).show();
                } else {
                    Toast.makeText(a, R.string.wrong_pin, Toast.LENGTH_SHORT).show();
                }
            });
        });
    }
}

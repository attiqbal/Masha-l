package org.mashal.tablet;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.admin.DevicePolicyManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Build;
import org.mashal.tablet.core.HubCa;

/**
 * Locking the tablet to the app.
 *
 * <p>As device owner (set once with adb, tablet/README.md) the app is a true kiosk: it is the
 * home screen, the status bar and other apps are out of reach, and it can install the hub's
 * certificate itself. Without device owner it falls back to Android's screen pinning, which a
 * pupil can undo with a button combination, and the operator installs the certificate in
 * Settings.
 */
final class Kiosk {
    private Kiosk() {}

    static ComponentName admin(Context c) {
        return new ComponentName(c, KioskAdmin.class);
    }

    static DevicePolicyManager dpm(Context c) {
        return (DevicePolicyManager) c.getSystemService(Context.DEVICE_POLICY_SERVICE);
    }

    static boolean isOwner(Context c) {
        return dpm(c).isDeviceOwnerApp(c.getPackageName());
    }

    /** As device owner: this app only, as the home screen, without the status bar. */
    static void applyOwnerPolicies(Context c) {
        if (!isOwner(c)) return;
        DevicePolicyManager d = dpm(c);
        ComponentName a = admin(c);
        d.setLockTaskPackages(a, new String[] {c.getPackageName()});
        if (Build.VERSION.SDK_INT >= 28) {
            // Keep the power menu, so a teacher can switch the tablet off.
            d.setLockTaskFeatures(a, DevicePolicyManager.LOCK_TASK_FEATURE_GLOBAL_ACTIONS);
        }
        IntentFilter home = new IntentFilter(Intent.ACTION_MAIN);
        home.addCategory(Intent.CATEGORY_HOME);
        home.addCategory(Intent.CATEGORY_DEFAULT);
        d.addPersistentPreferredActivity(a, home, new ComponentName(c, MainActivity.class));
        d.setStatusBarDisabled(a, true);
    }

    /** As device owner: put the hub's CA into the tablet's trust store, replacing an old one. */
    static boolean installCa(Context c, HubCa ca, HubCa previous) {
        if (!isOwner(c)) return false;
        DevicePolicyManager d = dpm(c);
        ComponentName a = admin(c);
        if (previous != null && !previous.fingerprint.equals(ca.fingerprint)) {
            d.uninstallCaCert(a, previous.der());
        }
        return d.installCaCert(a, ca.der());
    }

    static void lock(Activity activity) {
        ActivityManager am = (ActivityManager) activity.getSystemService(Context.ACTIVITY_SERVICE);
        if (am.getLockTaskModeState() != ActivityManager.LOCK_TASK_MODE_NONE) return;
        try {
            // Device owner: locks at once. Otherwise Android asks to pin the screen, where
            // screen pinning is switched on in Settings.
            activity.startLockTask();
        } catch (IllegalStateException | SecurityException ignored) {
            // Not allowed on this tablet; the app still keeps to the hub.
        }
    }

    static void unlock(Activity activity) {
        try {
            activity.stopLockTask();
        } catch (IllegalStateException | SecurityException ignored) {
            // was not locked
        }
    }

    /** Hands the tablet back: no longer home screen or device owner, so it can be uninstalled. */
    @SuppressWarnings("deprecation") // clearDeviceOwnerApp: the only way for an app to step down
    static void release(Activity activity) {
        if (!isOwner(activity)) return;
        DevicePolicyManager d = dpm(activity);
        ComponentName a = admin(activity);
        unlock(activity);
        d.setStatusBarDisabled(a, false);
        d.clearPackagePersistentPreferredActivities(a, activity.getPackageName());
        d.setLockTaskPackages(a, new String[0]);
        d.clearDeviceOwnerApp(activity.getPackageName());
    }
}

package org.mashal.tablet;

import android.app.Activity;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.security.KeyChain;
import android.text.InputType;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;
import org.mashal.tablet.core.AdminPin;
import org.mashal.tablet.core.Fingerprint;
import org.mashal.tablet.core.HubAddress;
import org.mashal.tablet.core.HubAdvert;
import org.mashal.tablet.core.HubCa;

/**
 * Setting up a tablet, once, by the operator (tablet/README.md):
 * operator PIN, find the hub, compare the certificate fingerprint with the hub's label, make
 * the tablet trust it, done. Every screen is plain Android views: no web page is trusted yet.
 */
public class SetupActivity extends Activity {
    static final String EXTRA_CHANGE = "change_hub";

    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private Prefs prefs;
    private LinearLayout page;
    private HubFinder finder;

    /** The hub being set up. */
    private String host;
    private int httpPort = 8000;
    private Integer httpsPort;
    private String serviceName;
    private String advertCa;
    private HubCa ca;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        setTitle(R.string.setup_title);
        prefs = new Prefs(this);
        ScrollView scroll = new ScrollView(this);
        page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(24);
        page.setPadding(pad, pad, pad, pad);
        scroll.addView(page);
        setContentView(scroll);
        if (prefs.pinHash() == null) pinStep();
        else findStep();
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (finder != null) finder.stop();
    }

    @Override
    protected void onDestroy() {
        io.shutdownNow();
        super.onDestroy();
    }

    // --- 1. operator PIN ---------------------------------------------------------------------

    private void pinStep() {
        clear();
        text(getString(R.string.pin_intro));
        EditText pin = pinField(R.string.pin_hint);
        EditText again = pinField(R.string.pin_again_hint);
        TextView error = text("");
        button(R.string.next, v -> {
            String a = pin.getText().toString();
            String problem = AdminPin.problem(a);
            if (problem == null && !a.equals(again.getText().toString())) {
                problem = getString(R.string.pin_mismatch);
            }
            if (problem != null) {
                error.setText(problem);
                return;
            }
            v.setEnabled(false);
            io.execute(() -> {
                String hash = AdminPin.hash(a);
                main.post(() -> {
                    prefs.savePin(hash);
                    findStep();
                });
            });
        });
    }

    // --- 2. find the hub ---------------------------------------------------------------------

    private void findStep() {
        clear();
        TextView status = text(getString(R.string.finding));
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        page.addView(list);
        EditText typed = new EditText(this);
        typed.setHint(R.string.typed_hint);
        typed.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        page.addView(typed);
        TextView error = text("");
        button(R.string.use_address, v -> {
            try {
                HubAddress.Typed t = HubAddress.parseTyped(typed.getText().toString());
                chooseTyped(t);
            } catch (IllegalArgumentException e) {
                error.setText(e.getMessage());
            }
        });
        if (getIntent().getBooleanExtra(EXTRA_CHANGE, false)) {
            button(R.string.back, v -> backToKiosk());
        }

        finder = new HubFinder(this, hubs -> showHubs(list, hubs));
        finder.start();
        main.postDelayed(() -> {
            if (list.getChildCount() == 0) status.setText(R.string.none_found);
        }, 6000);
    }

    private void showHubs(LinearLayout list, List<HubAdvert> hubs) {
        list.removeAllViews();
        for (HubAdvert h : hubs) {
            Button b = new Button(this);
            b.setAllCaps(false);
            b.setText(h.name + "\n" + h.host + (h.https() ? "" : "  (HTTP)"));
            b.setOnClickListener(v -> chooseAdvert(h));
            list.addView(b);
        }
    }

    private void chooseAdvert(HubAdvert h) {
        finder.stop();
        host = h.host;
        httpPort = h.httpPort;
        httpsPort = h.httpsPort;
        serviceName = h.name;
        advertCa = h.caShort;
        contact();
    }

    private void chooseTyped(HubAddress.Typed t) {
        finder.stop();
        host = t.host;
        // Set-up always starts over plain HTTP; someone may type the HTTPS port by habit.
        httpPort = t.port == null || t.port == 8443 ? 8000 : t.port;
        httpsPort = null;
        serviceName = "";
        advertCa = null;
        contact();
    }

    /** Ask the hub, over plain HTTP, whether it has HTTPS, and fetch its CA. */
    private void contact() {
        clear();
        text(getString(R.string.contacting));
        String httpOrigin = HubAddress.origin("http", host, httpPort);
        io.execute(() -> {
            try {
                JSONObject id = HubClient.identity(httpOrigin, null);
                if (!"mashal".equals(id.optString("app"))) throw new java.io.IOException("not a Masha'l hub");
                if (!id.optBoolean("https")) {
                    main.post(this::noHttpsStep);
                    return;
                }
                HubCa got = HubCa.parse(HubClient.fetchCa(httpOrigin));
                boolean consistent = Fingerprint.same(got.fingerprint, id.optString("ca_sha256", ""))
                        && (advertCa == null || Fingerprint.matchesShort(got.fingerprint, advertCa));
                int port = id.optInt("https_port", 8443);
                main.post(() -> {
                    if (!consistent) {
                        stop(getString(R.string.mismatch_advert));
                        return;
                    }
                    ca = got;
                    httpsPort = port;
                    compareStep();
                });
            } catch (Exception e) {
                main.post(() -> {
                    findStep();
                    text(getString(R.string.cannot_reach, String.valueOf(e.getMessage())));
                });
            }
        });
    }

    private void noHttpsStep() {
        clear();
        title(getString(R.string.no_https_title));
        text(getString(R.string.no_https_intro));
        button(R.string.use_without_https, v -> {
            prefs.saveHub("http", host, httpPort, httpPort, serviceName, null);
            finishSetup();
        });
        button(R.string.back, v -> findStep());
    }

    // --- 3. compare the fingerprint with the hub's label --------------------------------------

    private void compareStep() {
        clear();
        title(getString(R.string.compare_title));
        text(getString(R.string.compare_intro));
        TextView fp = text(Fingerprint.forReading(ca.fingerprint));
        fp.setTypeface(Typeface.MONOSPACE);
        fp.setTextSize(22);
        fp.setTextIsSelectable(false);
        button(R.string.they_match, v -> trustStep());
        button(R.string.they_differ, v -> stop(getString(R.string.differ_stop)));
    }

    // --- 4. trust it -------------------------------------------------------------------------

    private void trustStep() {
        clear();
        title(getString(R.string.trust_title));
        if (Kiosk.isOwner(this)) {
            text(getString(R.string.trust_owner));
            boolean ok = Kiosk.installCa(this, ca, prefs.ca());
            if (ok) {
                checkTrusted(null);
                return;
            }
        }
        TextView status;
        if (Build.VERSION.SDK_INT < 30) {
            // Up to Android 10 an app may hand a CA certificate to the system installer.
            text(getString(R.string.trust_old));
            button(R.string.install_cert, v -> {
                Intent i = KeyChain.createInstallIntent();
                i.putExtra(KeyChain.EXTRA_CERTIFICATE, ca.der());
                i.putExtra(KeyChain.EXTRA_NAME, "Masha'l hub");
                startActivity(i);
            });
        } else {
            // Android 11 and later: only the person, in Settings, can install a CA certificate.
            text(getString(R.string.trust_manual));
            button(R.string.save_cert, v -> saveCertificate());
            button(R.string.open_settings, v -> {
                try {
                    startActivity(new Intent(Settings.ACTION_SECURITY_SETTINGS));
                } catch (ActivityNotFoundException e) {
                    startActivity(new Intent(Settings.ACTION_SETTINGS));
                }
            });
        }
        status = text("");
        button(R.string.check, v -> checkTrusted(status));
    }

    private void saveCertificate() {
        DownloadManager dm = (DownloadManager) getSystemService(Context.DOWNLOAD_SERVICE);
        DownloadManager.Request r = new DownloadManager.Request(
                Uri.parse(HubAddress.origin("http", host, httpPort) + "/ops/ca.crt"));
        r.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, "mashal-hub-ca.crt");
        r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
        dm.enqueue(r);
        Toast.makeText(this, R.string.saved_to_downloads, Toast.LENGTH_LONG).show();
    }

    /** The tablet's own trust store must accept the hub, and the hub must be the one compared. */
    private void checkTrusted(TextView status) {
        String origin = HubAddress.origin("https", host, httpsPort);
        HubCa expected = ca;
        io.execute(() -> {
            boolean ok;
            try {
                ok = HubClient.trustedBySystem(origin)
                        && Fingerprint.same(
                                HubClient.identity(origin, expected).optString("ca_sha256", ""),
                                expected.fingerprint);
            } catch (Exception e) {
                ok = false;
            }
            boolean trusted = ok;
            main.post(() -> {
                if (trusted) {
                    prefs.saveHub("https", host, httpsPort, httpPort, serviceName, expected);
                    finishSetup();
                } else if (status != null) {
                    status.setText(R.string.not_trusted_yet);
                } else {
                    trustStepManualFallback();
                }
            });
        });
    }

    /** Device owner installed the CA but the check still failed: show the manual steps. */
    private void trustStepManualFallback() {
        clear();
        title(getString(R.string.trust_title));
        text(getString(R.string.not_trusted_yet));
        TextView status = text("");
        button(R.string.check, v -> checkTrusted(status));
        button(R.string.back, v -> findStep());
    }

    private void finishSetup() {
        Toast.makeText(this, R.string.done, Toast.LENGTH_LONG).show();
        Kiosk.applyOwnerPolicies(this);
        backToKiosk();
    }

    private void backToKiosk() {
        Intent i = new Intent(this, MainActivity.class);
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        startActivity(i);
        finish();
    }

    private void stop(String why) {
        clear();
        TextView t = text(why);
        t.setTextSize(20);
        button(R.string.back, v -> findStep());
    }

    // --- small view helpers ------------------------------------------------------------------

    private void clear() {
        page.removeAllViews();
    }

    private TextView title(String s) {
        TextView t = text(s);
        t.setTextSize(24);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private TextView text(String s) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(18);
        t.setPadding(0, dp(8), 0, dp(8));
        page.addView(t);
        return t;
    }

    private EditText pinField(int hint) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_VARIATION_PASSWORD);
        page.addView(e);
        return e;
    }

    private void button(int label, View.OnClickListener l) {
        Button b = new Button(this);
        b.setText(label);
        b.setOnClickListener(l);
        page.addView(b);
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}

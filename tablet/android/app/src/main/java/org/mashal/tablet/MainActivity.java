package org.mashal.tablet;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.Settings;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.CookieManager;
import android.webkit.GeolocationPermissions;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SslErrorHandler;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.io.ByteArrayInputStream;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;
import org.mashal.tablet.core.HubAdvert;
import org.mashal.tablet.core.HubCa;
import org.mashal.tablet.core.HubChoice;
import org.mashal.tablet.core.HubIdentity;
import org.mashal.tablet.core.UrlGate;

/**
 * The kiosk: one full-screen WebView that shows only the school hub.
 *
 * <p>On every start it looks for its hub on the Wi-Fi (the hub's address may have changed),
 * checks the hub is the one it was set up with, and opens it. When the Wi-Fi is down it still
 * opens the hub's address: the library's service worker then serves the pupil's kept pages.
 */
public class MainActivity extends Activity {
    private static final int REQ_MIC = 7;
    private static final long FIND_MS = 4000;
    private static final long RETRY_MS = 15_000;

    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private Prefs prefs;
    private FrameLayout root;
    private WebView web;
    private TextView banner;
    private volatile UrlGate gate;
    private HubFinder finder;
    private PermissionRequest pendingMic;
    private int cornerTaps;
    private long firstTap;
    private boolean otherHub;
    private boolean failed;
    private static final String BLANK = "<html><body style=\"background:#fffbf5\"></body></html>";

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = new Prefs(this);
        if (!prefs.enrolled()) {
            startActivity(new Intent(this, SetupActivity.class));
            finish();
            return;
        }
        Kiosk.applyOwnerPolicies(this);
        root = new FrameLayout(this);
        newWebView();
        banner = new TextView(this);
        banner.setTextSize(20);
        banner.setPadding(32, 24, 32, 24);
        banner.setBackgroundColor(Color.BLACK);
        banner.setTextColor(Color.WHITE);
        banner.setGravity(Gravity.CENTER);
        banner.setVisibility(View.GONE);
        root.addView(banner, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM));
        root.addView(cornerForOperator(), new FrameLayout.LayoutParams(dp(56), dp(56), Gravity.TOP | Gravity.START));
        setContentView(root);
        open(prefs.startUrl());
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (prefs == null || !prefs.enrolled()) return;
        hideSystemBars();
        Kiosk.lock(this);
        findOwnHub();
        checkHub();
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush(); // keep the class sign-in across restarts
        if (finder != null) finder.stop();
        main.removeCallbacksAndMessages(null);
    }

    @Override
    protected void onDestroy() {
        io.shutdownNow();
        if (web != null) web.destroy();
        super.onDestroy();
    }

    @Override
    @SuppressWarnings("deprecation") // the app does not opt in to predictive back
    public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        // Never leave the kiosk with Back.
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemBars();
    }

    // --- the hub -----------------------------------------------------------------------------

    private void open(String url) {
        gate = new UrlGate(prefs.scheme(), prefs.host(), prefs.port());
        web.loadUrl(url);
    }

    /** Look for the hub on the Wi-Fi; if it answers from a new address, move there. */
    private void findOwnHub() {
        if (finder == null) {
            finder = new HubFinder(this, this::onHubs);
        }
        finder.start();
        main.postDelayed(() -> finder.stop(), FIND_MS);
    }

    private void onHubs(List<HubAdvert> hubs) {
        HubAdvert own = HubChoice.own(hubs, prefs.fingerprint(), prefs.serviceName());
        if (own == null || own.host.equals(prefs.host())) return;
        prefs.moveTo(own.host);
        open(prefs.startUrl());
        checkHub();
    }

    /** Ask the hub who it is, trusting only the enrolled CA. */
    private void checkHub() {
        String origin = prefs.origin();
        HubCa ca = prefs.ca();
        String enrolled = prefs.fingerprint();
        io.execute(() -> {
            HubIdentity.Result r;
            try {
                JSONObject id = HubClient.identity(origin, ca);
                r = HubIdentity.check(id.optString("app"), id.optString("ca_sha256", null), enrolled);
            } catch (Exception unreachable) {
                return; // offline, or Wi-Fi down: the kept pages still work
            }
            HubIdentity.Result result = r;
            main.post(() -> {
                otherHub = result != HubIdentity.Result.OK;
                if (otherHub) {
                    web.stopLoading();
                    web.loadUrl("about:blank");
                    show(getString(R.string.other_hub));
                }
            });
        });
    }

    // --- the WebView -------------------------------------------------------------------------

    @SuppressLint("SetJavaScriptEnabled")
    private void newWebView() {
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true); // the library's outbox and practice deck
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setGeolocationEnabled(false);
        s.setSupportMultipleWindows(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setTextZoom(100); // the hub's pages have their own text size buttons
        // Marks this as a pupil tablet, so the hub never opens its AI tools or help desk here,
        // even after cookies are cleared (mashal/ai/routes.py, on_pupil_device).
        s.setUserAgentString(s.getUserAgentString() + " MashalTablet/1");
        s.setMediaPlaybackRequiresUserGesture(true);
        if (Build.VERSION.SDK_INT >= 26) s.setSafeBrowsingEnabled(false);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        WebView.setWebContentsDebuggingEnabled(
                (getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0);
        web.setWebViewClient(new KioskClient());
        web.setWebChromeClient(new KioskChrome());
        web.setDownloadListener((url, ua, cd, mime, len) ->
                Toast.makeText(this, R.string.downloads_off, Toast.LENGTH_SHORT).show());
        root.addView(web, 0, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
    }

    private final class KioskClient extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
            UrlGate g = gate;
            if (g != null && g.allowPage(req.getUrl().toString())) return false;
            Toast.makeText(MainActivity.this, R.string.blocked, Toast.LENGTH_SHORT).show();
            return true;
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            UrlGate g = gate;
            String url = req.getUrl().toString();
            if (g != null && (g.allowResource(url) || url.equals("about:blank"))) return null;
            return new WebResourceResponse("text/plain", "utf-8", 403, "Blocked",
                    Collections.emptyMap(), new ByteArrayInputStream(new byte[0]));
        }

        @Override
        public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
            // Never click through: the tablet must trust the hub's own authority.
            handler.cancel();
            failed = true;
            show(getString(R.string.hub_untrusted));
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
            if (!req.isForMainFrame()) return;
            failed = true;
            // A plain page instead of the browser's error page, which shows addresses.
            view.loadDataWithBaseURL(null, BLANK, "text/html", "utf-8", null);
            show(getString(R.string.hub_unreachable));
            main.postDelayed(() -> {
                if (!otherHub) view.loadUrl(prefs.startUrl());
            }, RETRY_MS);
        }

        @Override
        public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
            if (url != null && url.startsWith(prefs.origin())) failed = false;
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            if (!otherHub && !failed && url != null && url.startsWith(prefs.origin())) {
                banner.setVisibility(View.GONE);
            }
        }

        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            // Low-memory tablets lose the page renderer; start a fresh WebView, keep the app.
            root.removeView(web);
            web.destroy();
            newWebView();
            open(prefs.startUrl());
            return true;
        }
    }

    private final class KioskChrome extends WebChromeClient {
        @Override
        public void onPermissionRequest(PermissionRequest request) {
            UrlGate g = gate;
            boolean onlyMic = request.getResources().length == 1
                    && PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(request.getResources()[0]);
            if (g == null || !onlyMic || !g.sameOrigin(request.getOrigin().toString())) {
                request.deny();
                return;
            }
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                request.grant(request.getResources());
            } else {
                pendingMic = request;
                requestPermissions(new String[] {Manifest.permission.RECORD_AUDIO}, REQ_MIC);
            }
        }

        @Override
        public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback cb) {
            cb.invoke(origin, false, false);
        }

        @Override
        public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
            cb.onReceiveValue(null);
            return true;
        }
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] results) {
        if (code != REQ_MIC || pendingMic == null) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) {
            pendingMic.grant(pendingMic.getResources());
        } else {
            pendingMic.deny();
        }
        pendingMic = null;
    }

    // --- the operator ------------------------------------------------------------------------

    /** Five taps in the top corner within three seconds open the operator's PIN. */
    @SuppressLint("ClickableViewAccessibility")
    private View cornerForOperator() {
        View v = new View(this);
        v.setOnTouchListener((view, ev) -> {
            if (ev.getActionMasked() != MotionEvent.ACTION_DOWN) return false;
            long now = SystemClock.elapsedRealtime();
            if (now - firstTap > 3000) {
                firstTap = now;
                cornerTaps = 0;
            }
            if (++cornerTaps >= 5) {
                cornerTaps = 0;
                AdminGate.ask(this, prefs, this::operatorMenu);
            }
            return false; // the tap still reaches the page
        });
        return v;
    }

    private void operatorMenu() {
        boolean owner = Kiosk.isOwner(this);
        String[] items = owner
                ? new String[] {
                    getString(R.string.admin_reload), getString(R.string.admin_epaper),
                    getString(R.string.admin_lcd), getString(R.string.admin_auto),
                    getString(R.string.admin_change_hub), getString(R.string.admin_leave),
                    getString(R.string.admin_release)}
                : new String[] {
                    getString(R.string.admin_reload), getString(R.string.admin_epaper),
                    getString(R.string.admin_lcd), getString(R.string.admin_auto),
                    getString(R.string.admin_change_hub), getString(R.string.admin_leave)};
        new AlertDialog.Builder(this)
                .setItems(items, (d, which) -> {
                    switch (which) {
                        case 0 -> open(prefs.startUrl());
                        case 1 -> screenMode("'epaper'");
                        case 2 -> screenMode("'lcd'");
                        case 3 -> screenMode("null");
                        case 4 -> {
                            Kiosk.unlock(this);
                            startActivity(new Intent(this, SetupActivity.class).putExtra(SetupActivity.EXTRA_CHANGE, true));
                        }
                        case 5 -> {
                            Kiosk.unlock(this);
                            startActivity(new Intent(Settings.ACTION_SETTINGS));
                        }
                        case 6 -> {
                            Kiosk.release(this);
                            startActivity(new Intent(Settings.ACTION_SETTINGS));
                            finish();
                        }
                        default -> { }
                    }
                })
                .setNegativeButton(R.string.cancel, null)
                .show();
    }

    /** The same setting as on the hub's /tablet/display-test page (mashal/web/static/display.js). */
    private void screenMode(String value) {
        String js = "try{var v=" + value + ";if(v===null){localStorage.removeItem('mashal.display')}"
                + "else{localStorage.setItem('mashal.display',v)}}catch(e){};location.reload();";
        web.evaluateJavascript(js, null);
    }

    // --- screen ------------------------------------------------------------------------------

    private void show(String text) {
        banner.setText(text);
        banner.setVisibility(View.VISIBLE);
    }

    @SuppressWarnings("deprecation") // the flags are the only way before Android 11
    private void hideSystemBars() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}

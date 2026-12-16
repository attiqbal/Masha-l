package org.mashal.tablet;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLException;
import org.json.JSONException;
import org.json.JSONObject;
import org.mashal.tablet.core.HubCa;

/** The app's own requests to the hub. Call from a background thread. */
final class HubClient {
    static final int TIMEOUT_MS = 5000;
    static final int MAX_BYTES = 64 * 1024;

    private HubClient() {}

    /** The hub's public CA certificate, over plain HTTP (the tablet does not trust it yet). */
    static byte[] fetchCa(String httpOrigin) throws IOException {
        return get(httpOrigin + "/ops/ca.crt", null);
    }

    /** /tablet/hub.json. Over HTTPS, only a server signed by {@code ca} is accepted. */
    static JSONObject identity(String origin, HubCa ca) throws IOException {
        try {
            return new JSONObject(new String(get(origin + "/tablet/hub.json", ca), StandardCharsets.UTF_8));
        } catch (JSONException e) {
            throw new IOException("not a Masha'l hub", e);
        }
    }

    /**
     * True if the tablet's own trust store (what the WebView uses) accepts the hub's HTTPS
     * certificate. False on a certificate error. IOException if the hub cannot be reached.
     */
    static boolean trustedBySystem(String httpsOrigin) throws IOException {
        try {
            get(httpsOrigin + "/tablet/hub.json", null);
            return true;
        } catch (SSLException e) {
            return false;
        }
    }

    private static byte[] get(String url, HubCa pinned) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            if (pinned != null && c instanceof HttpsURLConnection) {
                try {
                    ((HttpsURLConnection) c).setSSLSocketFactory(pinned.sslContext().getSocketFactory());
                } catch (GeneralSecurityException e) {
                    throw new IOException(e);
                }
            }
            c.setConnectTimeout(TIMEOUT_MS);
            c.setReadTimeout(TIMEOUT_MS);
            c.setInstanceFollowRedirects(false);
            c.setUseCaches(false);
            int code = c.getResponseCode();
            if (code != 200) throw new IOException("HTTP " + code);
            try (InputStream in = c.getInputStream()) {
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                int n;
                while ((n = in.read(buf)) > 0) {
                    out.write(buf, 0, n);
                    if (out.size() > MAX_BYTES) throw new IOException("answer too large");
                }
                return out.toByteArray();
            }
        } finally {
            c.disconnect();
        }
    }
}

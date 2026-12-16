package org.mashal.tablet;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Base64;
import java.security.cert.CertificateException;
import org.mashal.tablet.core.HubAddress;
import org.mashal.tablet.core.HubCa;

/** What the tablet remembers: its hub, the hub's CA, and the operator PIN hash. */
final class Prefs {
    private final SharedPreferences p;

    Prefs(Context c) {
        p = c.getSharedPreferences("hub", Context.MODE_PRIVATE);
    }

    boolean enrolled() {
        return host() != null && pinHash() != null;
    }

    String scheme() {
        return p.getString("scheme", "https");
    }

    String host() {
        return p.getString("host", null);
    }

    int port() {
        return p.getInt("port", 8443);
    }

    int httpPort() {
        return p.getInt("http_port", 8000);
    }

    String serviceName() {
        return p.getString("service", "");
    }

    /** Null for a hub without HTTPS. */
    String fingerprint() {
        return p.getString("fingerprint", null);
    }

    String pinHash() {
        return p.getString("pin", null);
    }

    String origin() {
        return HubAddress.origin(scheme(), host(), port());
    }

    String startUrl() {
        return origin() + "/";
    }

    HubCa ca() {
        String b64 = p.getString("ca", null);
        if (b64 == null) return null;
        try {
            return HubCa.parse(Base64.decode(b64, Base64.NO_WRAP));
        } catch (CertificateException | IllegalArgumentException e) {
            return null;
        }
    }

    void savePin(String hash) {
        p.edit().putString("pin", hash).apply();
    }

    void saveHub(String scheme, String host, int port, int httpPort, String service, HubCa ca) {
        SharedPreferences.Editor e = p.edit()
                .putString("scheme", scheme)
                .putString("host", host)
                .putInt("port", port)
                .putInt("http_port", httpPort)
                .putString("service", service == null ? "" : service);
        if (ca == null) {
            e.remove("ca").remove("fingerprint");
        } else {
            e.putString("ca", Base64.encodeToString(ca.der(), Base64.NO_WRAP))
                    .putString("fingerprint", ca.fingerprint);
        }
        e.commit();
    }

    /** The hub answered from a new address (its CA still matches). */
    void moveTo(String host) {
        p.edit().putString("host", host).commit();
    }
}

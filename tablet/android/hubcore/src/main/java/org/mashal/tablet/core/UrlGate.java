package org.mashal.tablet.core;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;

/**
 * Keeps the kiosk on the school hub: pages may only come from the hub's one origin (scheme,
 * address and port). Everything else, the internet included, is refused.
 */
public final class UrlGate {
    private final String scheme;
    private final String host;
    private final int port;

    public UrlGate(String scheme, String host, int port) {
        this.scheme = scheme.toLowerCase(Locale.ROOT);
        this.host = host.toLowerCase(Locale.ROOT);
        this.port = port;
    }

    public String origin() {
        return HubAddress.origin(scheme, host, port);
    }

    /** A page the WebView may open. */
    public boolean allowPage(String url) {
        return sameOrigin(url);
    }

    /** A picture, script, sound or other part of a page. */
    public boolean allowResource(String url) {
        if (url == null) return false;
        String lower = url.toLowerCase(Locale.ROOT);
        // Made inside the page itself, never fetched from anywhere.
        if (lower.startsWith("data:") || lower.startsWith("blob:" + origin() + "/")) return true;
        return sameOrigin(url);
    }

    public boolean sameOrigin(String url) {
        if (url == null) return false;
        URI u;
        try {
            u = new URI(url);
        } catch (URISyntaxException e) {
            return false;
        }
        if (u.getRawUserInfo() != null) return false; // "https://hub@elsewhere/" tricks
        String s = u.getScheme();
        String h = u.getHost();
        if (s == null || h == null) return false;
        int p = u.getPort();
        if (p == -1) p = "https".equalsIgnoreCase(s) ? 443 : "http".equalsIgnoreCase(s) ? 80 : -1;
        return scheme.equals(s.toLowerCase(Locale.ROOT))
                && host.equals(h.toLowerCase(Locale.ROOT))
                && port == p;
    }
}

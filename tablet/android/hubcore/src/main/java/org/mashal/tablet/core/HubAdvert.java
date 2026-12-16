package org.mashal.tablet.core;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Objects;

/**
 * One hub found on the Wi-Fi by mDNS (service type {@value #SERVICE_TYPE}). Built from the TXT
 * records that {@code mashal/ops/mdns.py} publishes. An advert is only a hint: anyone on the
 * Wi-Fi can publish one, so the CA it leads to is still checked by the operator, by its full
 * fingerprint, before the tablet trusts it.
 */
public final class HubAdvert {
    public static final String SERVICE_TYPE = "_mashal._tcp";
    static final String SUPPORTED_VERSION = "1";

    public final String name;
    public final String host;
    public final int httpPort;
    /** Null when the hub has no HTTPS yet. */
    public final Integer httpsPort;
    /** First 16 hex digits of the CA fingerprint, or null without HTTPS. */
    public final String caShort;
    public final String version;

    public HubAdvert(
            String name, String host, int httpPort, Integer httpsPort, String caShort, String version) {
        this.name = Objects.requireNonNull(name);
        this.host = Objects.requireNonNull(host);
        this.httpPort = httpPort;
        this.httpsPort = httpsPort;
        this.caShort = caShort;
        this.version = version;
    }

    /**
     * Reads an advert. Throws IllegalArgumentException for anything that is not a Masha'l hub
     * on a private address, so the list only ever shows school hubs.
     */
    public static HubAdvert fromTxt(String name, String host, int port, Map<String, byte[]> txt) {
        if (!"mashal".equals(text(txt, "app"))) throw new IllegalArgumentException("not a Masha'l hub");
        if (!SUPPORTED_VERSION.equals(text(txt, "v"))) {
            throw new IllegalArgumentException("advert version " + text(txt, "v") + " not understood");
        }
        if (!HubAddress.isHubHost(host)) {
            throw new IllegalArgumentException("hub address is not on a private network: " + host);
        }
        int http = port(text(txt, "http"), -1);
        Integer https = txt.containsKey("https") ? port(text(txt, "https"), -1) : null;
        if (http < 0 && https == null) http = port;
        if (http < 0) http = 8000;
        String ca = text(txt, "ca");
        if (https != null && (ca == null || !ca.matches("[0-9a-f]{16}"))) {
            throw new IllegalArgumentException("HTTPS hub without a certificate fingerprint");
        }
        return new HubAdvert(name, host, http, https, https == null ? null : ca, text(txt, "ver"));
    }

    public boolean https() {
        return httpsPort != null;
    }

    /** Where the tablet should open the hub: HTTPS when the hub has it. */
    public String origin() {
        return https() ? HubAddress.origin("https", host, httpsPort) : httpOrigin();
    }

    public String httpOrigin() {
        return HubAddress.origin("http", host, httpPort);
    }

    private static String text(Map<String, byte[]> txt, String key) {
        byte[] v = txt.get(key);
        return v == null ? null : new String(v, StandardCharsets.UTF_8);
    }

    private static int port(String s, int fallback) {
        if (s == null) return fallback;
        try {
            int p = Integer.parseInt(s.trim());
            if (p < 1 || p > 65535) throw new IllegalArgumentException("bad port " + s);
            return p;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("bad port " + s, e);
        }
    }

    @Override
    public String toString() {
        return name + " (" + host + ")";
    }
}

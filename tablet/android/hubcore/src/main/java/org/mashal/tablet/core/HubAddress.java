package org.mashal.tablet.core;

import java.util.Locale;

/**
 * Which addresses the tablet will treat as a school hub: private IPv4 addresses and
 * {@code .local} names. These are also the only names the hub's own CA can vouch for
 * (mashal/ops/tls.py), so the tablet never needs to reach anything else.
 */
public final class HubAddress {
    private HubAddress() {}

    public static boolean isHubHost(String host) {
        if (host == null || host.isEmpty()) return false;
        String h = host.toLowerCase(Locale.ROOT);
        if (h.endsWith(".local")) return h.matches("[a-z0-9]([a-z0-9-]*[a-z0-9])?\\.local");
        return isPrivateIPv4(h);
    }

    public static boolean isPrivateIPv4(String s) {
        int[] b = ipv4(s);
        if (b == null) return false;
        return b[0] == 10
                || (b[0] == 172 && b[1] >= 16 && b[1] <= 31)
                || (b[0] == 192 && b[1] == 168)
                || b[0] == 127;
    }

    static int[] ipv4(String s) {
        String[] parts = s.split("\\.", -1);
        if (parts.length != 4) return null;
        int[] out = new int[4];
        for (int i = 0; i < 4; i++) {
            String p = parts[i];
            if (p.isEmpty() || p.length() > 3 || !p.chars().allMatch(Character::isDigit)) return null;
            if (p.length() > 1 && p.charAt(0) == '0') return null; // no octal-looking parts
            out[i] = Integer.parseInt(p);
            if (out[i] > 255) return null;
        }
        return out;
    }

    public static String origin(String scheme, String host, int port) {
        return scheme + "://" + host + ":" + port;
    }

    /** An address the operator typed: the host, and the port if they gave one. */
    public static final class Typed {
        public final String host;
        public final Integer port;

        Typed(String host, Integer port) {
            this.host = host;
            this.port = port;
        }
    }

    /**
     * Reads an address typed by the operator, such as "192.168.4.1" or "192.168.4.1:8000".
     * Throws IllegalArgumentException, with a message to show, for anything that is not a hub.
     */
    public static Typed parseTyped(String typed) {
        String t = typed == null ? "" : typed.trim();
        t = t.replaceFirst("^(?i)https?://", "");
        int slash = t.indexOf('/');
        if (slash >= 0) t = t.substring(0, slash);
        Integer port = null;
        int colon = t.lastIndexOf(':');
        if (colon >= 0) {
            try {
                port = Integer.parseInt(t.substring(colon + 1));
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException("Write the address like 192.168.4.1");
            }
            if (port < 1 || port > 65535) throw new IllegalArgumentException("No such port");
            t = t.substring(0, colon);
        }
        if (!isHubHost(t)) {
            throw new IllegalArgumentException(
                    "Only a hub on the school Wi-Fi (like 192.168.4.1 or name.local) can be used");
        }
        return new Typed(t.toLowerCase(Locale.ROOT), port);
    }
}

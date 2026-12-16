package org.mashal.tablet.core;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.security.cert.CertificateParsingException;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Locale;

/**
 * The hub CA's name constraints, checked by the tablet itself.
 *
 * <p>Java's PKIX validator refuses name constraints on a trust anchor ("not supported"), and
 * not every Android version applies them to user-installed authorities, so the app checks them
 * here. Only what {@code mashal-ops tls init} writes is understood: permitted DNS names and IPv4
 * ranges. Anything else (excluded subtrees, other name types) is refused, so an unexpected CA
 * fails closed.
 */
final class NameRules {
    final List<String> dns = new ArrayList<>();
    final List<byte[]> ipv4 = new ArrayList<>(); // 8 bytes: address then mask

    private NameRules() {}

    /** Reads the NameConstraints DER value. Throws IllegalArgumentException if not understood. */
    static NameRules parse(byte[] der) {
        if (der == null) throw new IllegalArgumentException("no name constraints");
        Der top = new Der(der, 0, der.length);
        Der seq = top.next(0x30);
        if (top.more()) throw new IllegalArgumentException("trailing bytes");
        NameRules r = new NameRules();
        Der permitted = seq.next(0xA0);
        if (seq.more()) throw new IllegalArgumentException("excluded subtrees are not supported");
        while (permitted.more()) {
            Der subtree = permitted.next(0x30);
            int tag = subtree.peek();
            if (tag == 0x82) {
                r.dns.add(new String(subtree.nextBytes(0x82), java.nio.charset.StandardCharsets.US_ASCII)
                        .toLowerCase(Locale.ROOT));
            } else if (tag == 0x87) {
                byte[] ip = subtree.nextBytes(0x87);
                if (ip.length != 8) throw new IllegalArgumentException("only IPv4 ranges are supported");
                r.ipv4.add(ip);
            } else {
                throw new IllegalArgumentException("name type " + tag + " is not supported");
            }
            if (subtree.more()) throw new IllegalArgumentException("subtree minimum/maximum not supported");
        }
        if (r.dns.isEmpty() && r.ipv4.isEmpty()) throw new IllegalArgumentException("empty constraints");
        return r;
    }

    boolean allowsDns(String name) {
        String n = name.toLowerCase(Locale.ROOT);
        for (String c : dns) {
            if (n.equals(c) || n.endsWith("." + c)) return true;
        }
        return false;
    }

    boolean allowsIp(String text) {
        byte[] a;
        try {
            if (!text.matches("[0-9.]+")) return false; // IPv6 is never permitted
            a = InetAddress.getByName(text).getAddress(); // a literal: no lookup is made
        } catch (UnknownHostException e) {
            return false;
        }
        if (a.length != 4) return false;
        for (byte[] c : ipv4) {
            boolean in = true;
            for (int i = 0; i < 4; i++) {
                if ((a[i] & c[4 + i]) != (c[i] & c[4 + i])) in = false;
            }
            if (in) return true;
        }
        return false;
    }

    private static final int[][] PRIVATE = {
        {10, 0, 0, 0, 255, 0, 0, 0},
        {172, 16, 0, 0, 255, 240, 0, 0},
        {192, 168, 0, 0, 255, 255, 0, 0},
        {127, 0, 0, 0, 255, 0, 0, 0},
    };

    /**
     * True if the constraints only reach names on the school network: single-label names,
     * {@code .local} names and private IPv4 ranges. A CA allowed "com" or 0.0.0.0/0 is refused.
     */
    boolean onlyLocal() {
        for (String d : dns) {
            if (d.isEmpty() || (d.contains(".") && !d.endsWith(".local")) || d.equals("local")) {
                return false;
            }
            // A bare label such as "com" or "pk" would cover every name under it. Hub names are
            // longer (macOS names hubs like "mac-mini"); short all-letter labels are refused.
            if (!d.contains(".") && d.matches("[a-z]{1,4}")) return false;
        }
        for (byte[] c : ipv4) {
            boolean inside = false;
            for (int[] n : PRIVATE) {
                boolean ok = true;
                for (int i = 0; i < 4; i++) {
                    int mask = c[4 + i] & 0xff;
                    if ((mask & n[4 + i]) != n[4 + i]) ok = false; // at least as narrow
                    if (((c[i] & 0xff) & n[4 + i]) != n[i]) ok = false; // and inside
                }
                if (ok) inside = true;
            }
            if (!inside) return false;
        }
        return true;
    }

    /** True if every name the certificate is for falls inside the constraints. */
    boolean allows(X509Certificate leaf) {
        Collection<List<?>> sans;
        try {
            sans = leaf.getSubjectAlternativeNames();
        } catch (CertificateParsingException e) {
            return false;
        }
        if (sans == null || sans.isEmpty()) return false; // a hub certificate always names itself
        for (List<?> san : sans) {
            int type = (Integer) san.get(0);
            String value = String.valueOf(san.get(1));
            if (type == 2 && allowsDns(value)) continue;
            if (type == 7 && allowsIp(value)) continue;
            return false;
        }
        return true;
    }

    /** The smallest DER reader that covers NameConstraints. */
    private static final class Der {
        final byte[] b;
        int pos;
        final int end;

        Der(byte[] b, int start, int end) {
            this.b = b;
            this.pos = start;
            this.end = end;
        }

        boolean more() {
            return pos < end;
        }

        int peek() {
            if (pos >= end) throw new IllegalArgumentException("truncated");
            return b[pos] & 0xff;
        }

        Der next(int tag) {
            int[] r = header(tag);
            Der d = new Der(b, r[0], r[0] + r[1]);
            pos = r[0] + r[1];
            return d;
        }

        byte[] nextBytes(int tag) {
            int[] r = header(tag);
            pos = r[0] + r[1];
            return java.util.Arrays.copyOfRange(b, r[0], r[0] + r[1]);
        }

        private int[] header(int tag) {
            if (peek() != tag) throw new IllegalArgumentException("unexpected tag " + peek());
            int p = pos + 1;
            if (p >= end) throw new IllegalArgumentException("truncated");
            int len = b[p++] & 0xff;
            if (len > 0x7f) {
                int n = len & 0x7f;
                if (n < 1 || n > 3 || p + n > end) throw new IllegalArgumentException("bad length");
                len = 0;
                for (int i = 0; i < n; i++) len = (len << 8) | (b[p++] & 0xff);
            }
            if (p + len > end) throw new IllegalArgumentException("truncated");
            return new int[] {p, len};
        }
    }
}

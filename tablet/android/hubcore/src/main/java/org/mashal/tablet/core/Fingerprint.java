package org.mashal.tablet.core;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;

/**
 * The hub CA's SHA-256 fingerprint, written exactly as {@code mashal-ops tls show} prints it
 * ("AB:CD:..."), so an operator can compare the tablet's screen with the hub's label.
 */
public final class Fingerprint {
    private Fingerprint() {}

    public static String sha256(byte[] der) {
        byte[] h;
        try {
            h = MessageDigest.getInstance("SHA-256").digest(der);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        StringBuilder sb = new StringBuilder(h.length * 3);
        for (int i = 0; i < h.length; i++) {
            if (i > 0) sb.append(':');
            sb.append(String.format(Locale.ROOT, "%02X", h[i] & 0xff));
        }
        return sb.toString();
    }

    /** The first 16 hex digits, lower case, as the hub puts in its mDNS advert ("ca=..."). */
    public static String shortForm(String fingerprint) {
        String hex = fingerprint.replace(":", "").toLowerCase(Locale.ROOT);
        return hex.substring(0, Math.min(16, hex.length()));
    }

    /** True if the advert's short form is the start of this fingerprint. Null or blank: false. */
    public static boolean matchesShort(String fingerprint, String shortForm) {
        if (fingerprint == null || shortForm == null || shortForm.length() < 16) return false;
        return shortForm(fingerprint).equals(shortForm.toLowerCase(Locale.ROOT));
    }

    /** Four lines of eight pairs, easier to read aloud and compare than one long line. */
    public static String forReading(String fingerprint) {
        String[] pairs = fingerprint.split(":");
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < pairs.length; i++) {
            if (i > 0) sb.append(i % 8 == 0 ? '\n' : ' ');
            sb.append(pairs[i]);
        }
        return sb.toString();
    }

    public static boolean same(String a, String b) {
        if (a == null || b == null) return false;
        return MessageDigest.isEqual(
                a.trim().toUpperCase(Locale.ROOT).getBytes(java.nio.charset.StandardCharsets.US_ASCII),
                b.trim().toUpperCase(Locale.ROOT).getBytes(java.nio.charset.StandardCharsets.US_ASCII));
    }
}

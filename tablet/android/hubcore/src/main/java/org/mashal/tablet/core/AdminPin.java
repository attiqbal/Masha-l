package org.mashal.tablet.core;

import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

/**
 * The operator's PIN that lets someone leave the kiosk or change the hub. Kept only as a salted
 * PBKDF2 hash. Cheap tablets are slow, so the work factor is modest; the PIN guards against a
 * curious child, not a determined attacker with the tablet's storage.
 */
public final class AdminPin {
    static final int ITERATIONS = 60_000;
    static final String PREFIX = "pbkdf2-sha256";

    private AdminPin() {}

    /** Null if acceptable, else why not. */
    public static String problem(String pin) {
        if (pin == null || !pin.matches("[0-9]{4,8}")) return "Use 4 to 8 digits.";
        if (pin.chars().distinct().count() == 1) return "Use different digits.";
        if ("0123456789".contains(pin) || "9876543210".contains(pin)) return "Avoid digits in a row.";
        return null;
    }

    public static String hash(String pin) {
        byte[] salt = new byte[16];
        new SecureRandom().nextBytes(salt);
        return hash(pin, salt, ITERATIONS);
    }

    static String hash(String pin, byte[] salt, int iterations) {
        Base64.Encoder b = Base64.getEncoder();
        return PREFIX + "$" + iterations + "$" + b.encodeToString(salt) + "$"
                + b.encodeToString(derive(pin, salt, iterations));
    }

    public static boolean verify(String pin, String stored) {
        if (pin == null || stored == null) return false;
        String[] parts = stored.split("\\$");
        if (parts.length != 4 || !PREFIX.equals(parts[0])) return false;
        try {
            int iterations = Integer.parseInt(parts[1]);
            byte[] salt = Base64.getDecoder().decode(parts[2]);
            byte[] want = Base64.getDecoder().decode(parts[3]);
            return MessageDigest.isEqual(want, derive(pin, salt, iterations));
        } catch (IllegalArgumentException e) {
            return false;
        }
    }

    private static byte[] derive(String pin, byte[] salt, int iterations) {
        try {
            PBEKeySpec spec = new PBEKeySpec(pin.toCharArray(), salt, iterations, 256);
            return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }
}

package org.mashal.tablet.core;

/**
 * The check the kiosk makes each time it starts: the hub's /tablet/hub.json, fetched over TLS
 * that trusts only the enrolled CA, must say it is a Masha'l hub with that same CA.
 */
public final class HubIdentity {
    private HubIdentity() {}

    public enum Result { OK, NOT_A_HUB, OTHER_HUB }

    public static Result check(String app, String caSha256, String enrolledFingerprint) {
        if (!"mashal".equals(app)) return Result.NOT_A_HUB;
        if (enrolledFingerprint == null) return Result.OK; // a hub set up without HTTPS
        return Fingerprint.same(caSha256, enrolledFingerprint) ? Result.OK : Result.OTHER_HUB;
    }
}

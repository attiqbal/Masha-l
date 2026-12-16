package org.mashal.tablet.core;

import java.util.ArrayList;
import java.util.List;

/** Which of the hubs found on the Wi-Fi is this tablet's own. */
public final class HubChoice {
    private HubChoice() {}

    /**
     * The tablet's hub among those found: the one whose CA matches the enrolled fingerprint
     * (its address may have changed), else the one with the saved name if it has no HTTPS.
     * Null if none fits; the tablet then keeps its last known address.
     */
    public static HubAdvert own(List<HubAdvert> found, String enrolledFingerprint, String savedName) {
        if (enrolledFingerprint != null && !enrolledFingerprint.isEmpty()) {
            for (HubAdvert h : found) {
                if (h.https() && Fingerprint.matchesShort(enrolledFingerprint, h.caShort)) return h;
            }
            return null;
        }
        for (HubAdvert h : found) {
            if (!h.https() && h.name.equals(savedName)) return h;
        }
        return null;
    }

    /** During set-up: pick by itself only when exactly one hub answered. */
    public static HubAdvert onlyOne(List<HubAdvert> found) {
        List<String> hosts = new ArrayList<>();
        HubAdvert one = null;
        for (HubAdvert h : found) {
            if (!hosts.contains(h.name)) {
                hosts.add(h.name);
                one = h;
            }
        }
        return hosts.size() == 1 ? one : null;
    }
}

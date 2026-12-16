package org.mashal.tablet.core;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.Test;

public class HubAdvertTest {
    static Map<String, byte[]> txt(String... kv) {
        Map<String, byte[]> m = new HashMap<>();
        for (int i = 0; i < kv.length; i += 2) m.put(kv[i], kv[i + 1].getBytes(StandardCharsets.UTF_8));
        return m;
    }

    // As mashal/ops/mdns.py publishes them.
    static final String FP = Certs.text("hub-ca.fingerprint");
    static final String SHORT = Fingerprint.shortForm(FP);

    static HubAdvert httpsHub(String host) {
        return HubAdvert.fromTxt("Masha'l khyber-hub-1", host, 8443,
                txt("v", "1", "app", "mashal", "ver", "0.1.0", "http", "8000", "path", "/", "https", "8443", "ca", SHORT));
    }

    @Test
    public void readsAnHttpsHub() {
        HubAdvert h = httpsHub("192.168.4.1");
        assertTrue(h.https());
        assertEquals("https://192.168.4.1:8443", h.origin());
        assertEquals("http://192.168.4.1:8000", h.httpOrigin());
        assertEquals(SHORT, h.caShort);
        assertEquals("0.1.0", h.version);
    }

    @Test
    public void readsAPlainHttpHub() {
        HubAdvert h = HubAdvert.fromTxt("Masha'l hub", "10.0.0.5", 8000,
                txt("v", "1", "app", "mashal", "http", "8000"));
        assertFalse(h.https());
        assertNull(h.caShort);
        assertEquals("http://10.0.0.5:8000", h.origin());
    }

    @Test
    public void refusesOtherServicesAndPublicAddresses() {
        assertThrows(IllegalArgumentException.class, () -> HubAdvert.fromTxt("x", "192.168.4.1", 80,
                txt("v", "1", "app", "printer")));
        assertThrows(IllegalArgumentException.class, () -> HubAdvert.fromTxt("x", "8.8.8.8", 8000,
                txt("v", "1", "app", "mashal", "http", "8000")));
        assertThrows(IllegalArgumentException.class, () -> HubAdvert.fromTxt("x", "192.168.4.1", 8000,
                txt("v", "2", "app", "mashal")));
        assertThrows(IllegalArgumentException.class, () -> HubAdvert.fromTxt("x", "192.168.4.1", 8443,
                txt("v", "1", "app", "mashal", "https", "8443")));
        assertThrows(IllegalArgumentException.class, () -> HubAdvert.fromTxt("x", "192.168.4.1", 8443,
                txt("v", "1", "app", "mashal", "http", "99999")));
    }

    @Test
    public void findsItsOwnHubAfterTheAddressChanged() {
        HubAdvert moved = httpsHub("192.168.4.77");
        HubAdvert other = HubAdvert.fromTxt("Masha'l other", "192.168.4.9", 8443,
                txt("v", "1", "app", "mashal", "http", "8000", "https", "8443", "ca", "0123456789abcdef"));
        assertSame(moved, HubChoice.own(List.of(other, moved), FP, "whatever"));
        assertNull(HubChoice.own(List.of(other), FP, "Masha'l khyber-hub-1"));
    }

    @Test
    public void plainHubIsFoundByName() {
        HubAdvert h = HubAdvert.fromTxt("Masha'l hub", "10.0.0.5", 8000, txt("v", "1", "app", "mashal"));
        assertSame(h, HubChoice.own(List.of(h), null, "Masha'l hub"));
        assertNull(HubChoice.own(List.of(h), null, "Masha'l elsewhere"));
    }

    @Test
    public void setUpPicksByItselfOnlyWhenOneHubAnswers() {
        HubAdvert a = httpsHub("192.168.4.1");
        HubAdvert a2 = httpsHub("192.168.4.1"); // the same hub seen twice (IPv4 and IPv6)
        HubAdvert b = HubAdvert.fromTxt("Masha'l b", "192.168.4.2", 8000, txt("v", "1", "app", "mashal"));
        assertSame(a, HubChoice.onlyOne(List.of(a, a2)));
        assertNull(HubChoice.onlyOne(List.of(a, b)));
        assertNull(HubChoice.onlyOne(List.of()));
    }
}

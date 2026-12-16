package org.mashal.tablet.core;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import java.io.ByteArrayOutputStream;
import org.junit.Test;

public class NameRulesTest {
    static NameRules hub() throws Exception {
        return NameRules.parse(HubCa.nameConstraints(Certs.cert("hub-ca.pem")));
    }

    @Test
    public void readsTheHubsConstraints() throws Exception {
        NameRules r = hub();
        assertTrue(r.dns.contains("khyber-hub-1.local"));
        assertEquals(4, r.ipv4.size());
        assertTrue(r.onlyLocal());
        assertTrue(r.allowsDns("Khyber-Hub-1.local"));
        assertTrue(r.allowsDns("mashal.local"));
        assertFalse(r.allowsDns("www.google.com"));
        assertFalse(r.allowsDns("evilkhyber-hub-1.local"));
        assertTrue(r.allowsIp("192.168.4.1"));
        assertTrue(r.allowsIp("10.9.8.7"));
        assertTrue(r.allowsIp("172.31.0.1"));
        assertFalse(r.allowsIp("172.32.0.1"));
        assertFalse(r.allowsIp("8.8.8.8"));
        assertFalse(r.allowsIp("::1"));
    }

    @Test
    public void leafNamesAreChecked() throws Exception {
        assertTrue(hub().allows(Certs.cert("hub-server.pem")));
        assertFalse(hub().allows(Certs.cert("hub-rogue-server.pem")));
    }

    // Hand-built NameConstraints, to test what a hub never makes.
    static byte[] tlv(int tag, byte[]... parts) {
        ByteArrayOutputStream body = new ByteArrayOutputStream();
        for (byte[] p : parts) body.writeBytes(p);
        byte[] b = body.toByteArray();
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        out.write(tag);
        if (b.length < 128) {
            out.write(b.length);
        } else {
            out.write(0x81);
            out.write(b.length);
        }
        out.writeBytes(b);
        return out.toByteArray();
    }

    static byte[] dns(String n) {
        return tlv(0x30, tlv(0x82, n.getBytes()));
    }

    static byte[] ip(int... v) {
        byte[] b = new byte[8];
        for (int i = 0; i < 8; i++) b[i] = (byte) v[i];
        return tlv(0x30, tlv(0x87, b));
    }

    static NameRules permitted(byte[]... subtrees) {
        return NameRules.parse(tlv(0x30, tlv(0xA0, subtrees)));
    }

    @Test
    public void broadConstraintsAreNotLocal() {
        assertFalse(permitted(dns("com")).onlyLocal());
        assertFalse(permitted(dns("pk")).onlyLocal());
        assertFalse(permitted(dns("example.org")).onlyLocal());
        assertFalse(permitted(dns("local")).onlyLocal());
        assertFalse(permitted(ip(0, 0, 0, 0, 0, 0, 0, 0)).onlyLocal());
        assertFalse(permitted(ip(192, 0, 0, 0, 255, 0, 0, 0)).onlyLocal());
        assertTrue(permitted(dns("school-hub"), ip(192, 168, 4, 0, 255, 255, 255, 0)).onlyLocal());
    }

    @Test
    public void unknownShapesFailClosed() {
        assertThrows(IllegalArgumentException.class, () -> NameRules.parse(null));
        assertThrows(IllegalArgumentException.class, () -> NameRules.parse(new byte[] {0x30, 0x05}));
        // Excluded subtrees.
        assertThrows(IllegalArgumentException.class,
                () -> NameRules.parse(tlv(0x30, tlv(0xA0, dns("hub")), tlv(0xA1, dns("x")))));
        // Only excluded, nothing permitted.
        assertThrows(IllegalArgumentException.class, () -> NameRules.parse(tlv(0x30, tlv(0xA1, dns("x")))));
        // An e-mail constraint.
        assertThrows(IllegalArgumentException.class,
                () -> permitted(tlv(0x30, tlv(0x81, "a@b".getBytes()))));
        // IPv6 range.
        assertThrows(IllegalArgumentException.class, () -> permitted(tlv(0x30, tlv(0x87, new byte[32]))));
    }
}

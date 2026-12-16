package org.mashal.tablet.core;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class SmallPartsTest {
    @Test
    public void hubAddresses() {
        for (String ok : new String[] {"192.168.4.1", "10.1.2.3", "172.16.0.1", "172.31.255.255", "khyber-hub-1.local", "mashal.local"}) {
            assertTrue(ok, HubAddress.isHubHost(ok));
        }
        for (String bad : new String[] {"8.8.8.8", "172.32.0.1", "192.169.1.1", "example.com", "a.b.local", "", "192.168.4", "192.168.04.1", "1.2.3.4.5", "-x.local"}) {
            assertFalse(bad, HubAddress.isHubHost(bad));
        }
    }

    @Test
    public void typedAddresses() {
        HubAddress.Typed t = HubAddress.parseTyped(" http://192.168.4.1:8000/ops/enrol ");
        assertEquals("192.168.4.1", t.host);
        assertEquals(Integer.valueOf(8000), t.port);
        assertNull(HubAddress.parseTyped("Khyber-Hub-1.local").port);
        assertEquals("khyber-hub-1.local", HubAddress.parseTyped("Khyber-Hub-1.local").host);
        assertThrows(IllegalArgumentException.class, () -> HubAddress.parseTyped("google.com"));
        assertThrows(IllegalArgumentException.class, () -> HubAddress.parseTyped("192.168.4.1:abc"));
        assertThrows(IllegalArgumentException.class, () -> HubAddress.parseTyped("192.168.4.1:0"));
    }

    @Test
    public void gateKeepsTheKioskOnTheHub() {
        UrlGate g = new UrlGate("https", "192.168.4.1", 8443);
        assertTrue(g.allowPage("https://192.168.4.1:8443/library/"));
        assertTrue(g.allowPage("HTTPS://192.168.4.1:8443/"));
        assertFalse(g.allowPage("http://192.168.4.1:8000/"));
        assertFalse(g.allowPage("https://192.168.4.1/"));
        assertFalse(g.allowPage("https://192.168.4.2:8443/"));
        assertFalse(g.allowPage("https://www.google.com/"));
        assertFalse(g.allowPage("https://192.168.4.1:8443@evil.example/"));
        assertFalse(g.allowPage("intent://scan/#Intent;scheme=zxing;end"));
        assertFalse(g.allowPage("file:///sdcard/x.html"));
        assertFalse(g.allowPage("javascript:alert(1)"));
        assertFalse(g.allowPage(null));
        assertFalse(g.allowPage("not a url"));
        assertTrue(g.allowResource("data:image/png;base64,AAAA"));
        assertTrue(g.allowResource("blob:https://192.168.4.1:8443/1234"));
        assertFalse(g.allowResource("blob:https://evil.example/1234"));
        assertFalse(g.allowResource("https://fonts.googleapis.com/css"));
    }

    @Test
    public void defaultPortsCount() {
        UrlGate g = new UrlGate("http", "10.0.0.5", 80);
        assertTrue(g.allowPage("http://10.0.0.5/"));
        assertTrue(g.allowPage("http://10.0.0.5:80/x"));
    }

    @Test
    public void fingerprintForms() {
        String fp = Certs.text("hub-ca.fingerprint");
        assertEquals(95, fp.length());
        assertEquals(16, Fingerprint.shortForm(fp).length());
        assertTrue(Fingerprint.matchesShort(fp, Fingerprint.shortForm(fp).toUpperCase()));
        assertFalse(Fingerprint.matchesShort(fp, "0000000000000000"));
        assertFalse(Fingerprint.matchesShort(fp, "ab"));
        assertFalse(Fingerprint.matchesShort(null, "ab"));
        assertEquals(4, Fingerprint.forReading(fp).split("\n").length);
        assertTrue(Fingerprint.same(fp, " " + fp.toLowerCase() + " "));
        assertFalse(Fingerprint.same(fp, Certs.text("other-ca.fingerprint")));
    }

    @Test
    public void adminPin() {
        assertNull(AdminPin.problem("4719"));
        assertNotNull(AdminPin.problem("123"));
        assertNotNull(AdminPin.problem("1111"));
        assertNotNull(AdminPin.problem("1234"));
        assertNotNull(AdminPin.problem("98765"));
        assertNotNull(AdminPin.problem("12a4"));
        String h = AdminPin.hash("4719");
        assertTrue(h.startsWith("pbkdf2-sha256$"));
        assertTrue(AdminPin.verify("4719", h));
        assertFalse(AdminPin.verify("4718", h));
        assertFalse(AdminPin.verify("4719", "plain"));
        assertFalse(AdminPin.verify("4719", "pbkdf2-sha256$x$y$z"));
        assertFalse(AdminPin.hash("4719").equals(h)); // salted
    }

    @Test
    public void hubIdentity() {
        String fp = Certs.text("hub-ca.fingerprint");
        assertEquals(HubIdentity.Result.OK, HubIdentity.check("mashal", fp, fp));
        assertEquals(HubIdentity.Result.OTHER_HUB, HubIdentity.check("mashal", Certs.text("other-ca.fingerprint"), fp));
        assertEquals(HubIdentity.Result.OTHER_HUB, HubIdentity.check("mashal", null, fp));
        assertEquals(HubIdentity.Result.NOT_A_HUB, HubIdentity.check("router", fp, fp));
        assertEquals(HubIdentity.Result.OK, HubIdentity.check("mashal", null, null));
    }
}

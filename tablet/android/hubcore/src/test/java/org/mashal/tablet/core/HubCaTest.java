package org.mashal.tablet.core;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.Date;
import org.junit.Test;

public class HubCaTest {
    // The test certificates were made on this date; check chains on it so the tests never expire.
    private final Date made = Certs.cert0NotBefore();

    @Test
    public void fingerprintMatchesWhatTheHubPrints() throws Exception {
        HubCa der = HubCa.parse(Certs.bytes("hub-ca.der"));
        HubCa pem = HubCa.parse(Certs.bytes("hub-ca.pem"));
        assertEquals(Certs.text("hub-ca.fingerprint"), der.fingerprint);
        assertEquals(der.fingerprint, pem.fingerprint);
    }

    @Test
    public void hubCaSignsItsOwnServerButNotAnotherHubs() throws Exception {
        HubCa ca = HubCa.parse(Certs.bytes("hub-ca.der"));
        X509Certificate own = Certs.cert("hub-server.pem");
        X509Certificate other = Certs.cert("other-server.pem");
        assertTrue(ca.signed(new X509Certificate[] {own}, made));
        assertTrue(ca.signed(new X509Certificate[] {own, ca.cert}, made));
        assertFalse(ca.signed(new X509Certificate[] {other}, made));
        assertFalse(ca.signed(new X509Certificate[] {}, made));
    }

    @Test
    public void trustManagerAcceptsOnlyThisHub() throws Exception {
        HubCa ca = HubCa.parse(Certs.bytes("hub-ca.der"));
        javax.net.ssl.X509TrustManager tm = ca.trustManager();
        X509Certificate own = Certs.cert("hub-server.pem");
        if (own.getNotAfter().after(new Date())) tm.checkServerTrusted(new X509Certificate[] {own}, "ECDHE_ECDSA");
        assertThrows(CertificateException.class,
                () -> tm.checkServerTrusted(new X509Certificate[] {Certs.cert("other-server.pem")}, "ECDHE_ECDSA"));
        assertThrows(CertificateException.class,
                () -> tm.checkServerTrusted(new X509Certificate[] {Certs.cert("hub-rogue-server.pem")}, "ECDHE_ECDSA"));
        assertEquals(1, tm.getAcceptedIssuers().length);
    }

    @Test
    public void stolenHubKeyCannotVouchForAWebsite() throws Exception {
        HubCa ca = HubCa.parse(Certs.bytes("hub-ca.der"));
        X509Certificate rogue = Certs.cert("hub-rogue-server.pem");
        assertFalse(ca.signed(new X509Certificate[] {rogue}, made));
    }

    @Test
    public void expiredServerCertificateIsRefused() throws Exception {
        HubCa ca = HubCa.parse(Certs.bytes("hub-ca.der"));
        X509Certificate own = Certs.cert("hub-server.pem");
        Date after = new Date(own.getNotAfter().getTime() + 86_400_000L);
        assertFalse(ca.signed(new X509Certificate[] {own}, after));
    }

    @Test
    public void caWithoutNameConstraintsIsNeverTrusted() throws Exception {
        X509Certificate c = Certs.cert("unconstrained-ca.pem");
        assertNotNull(HubCa.problem(c));
        assertThrows(CertificateException.class, () -> HubCa.parse(Certs.bytes("unconstrained-ca.pem")));
    }

    @Test
    public void serverCertificateIsNotACa() throws Exception {
        assertThrows(CertificateException.class, () -> HubCa.parse(Certs.bytes("hub-server.pem")));
    }

    @Test
    public void damagedFileIsRefused() {
        assertThrows(CertificateException.class,
                () -> HubCa.parse("-----BEGIN CERTIFICATE-----\n@@@\n".getBytes()));
        assertThrows(CertificateException.class, () -> HubCa.parse(new byte[] {1, 2, 3}));
    }

    @Test
    public void pemRoundTrips() throws Exception {
        HubCa ca = HubCa.parse(Certs.bytes("hub-ca.der"));
        assertEquals(ca.fingerprint, HubCa.parse(ca.pem().getBytes()).fingerprint);
        assertNull(HubCa.problem(ca.cert));
        assertNotNull(ca.trustManager());
        assertNotNull(ca.sslContext());
    }
}

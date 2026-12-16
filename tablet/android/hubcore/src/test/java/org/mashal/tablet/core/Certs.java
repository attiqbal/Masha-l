package org.mashal.tablet.core;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.cert.X509Certificate;

/** Test certificates made by the hub's own `mashal-ops tls init` (certificates only, no keys). */
final class Certs {
    static byte[] bytes(String name) {
        try (InputStream in = Certs.class.getResourceAsStream("/certs/" + name)) {
            if (in == null) throw new IllegalStateException("missing " + name);
            return in.readAllBytes();
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    static String text(String name) {
        return new String(bytes(name), StandardCharsets.US_ASCII).trim();
    }

    /** When the test certificates were made, plus a day: a date on which all are valid. */
    static java.util.Date cert0NotBefore() {
        try {
            return new java.util.Date(cert("hub-server.pem").getNotBefore().getTime() + 86_400_000L);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    static X509Certificate cert(String name) throws Exception {
        return HubCa.certificate(bytes(name));
    }
}

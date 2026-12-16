package org.mashal.tablet.core;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.PKIXParameters;
import java.security.cert.TrustAnchor;
import java.security.cert.X509Certificate;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collections;
import java.util.Date;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;

/**
 * The hub's own certificate authority, as the tablet keeps it after enrolment.
 *
 * <p>The tablet accepts a CA only if it is a CA and carries critical name constraints, as every
 * hub CA made by {@code mashal-ops tls init} does. Without constraints a CA could vouch for any
 * website, and a tablet set up as device owner installs it without further questions.
 */
public final class HubCa {
    static final String NAME_CONSTRAINTS_OID = "2.5.29.30";

    public final X509Certificate cert;
    public final String fingerprint;
    private final NameRules rules;

    private HubCa(X509Certificate cert, NameRules rules) {
        this.cert = cert;
        this.rules = rules;
        this.fingerprint = Fingerprint.sha256(encoded(cert));
    }

    /** Reads a CA certificate (DER, as /ops/ca.crt serves it, or PEM) and checks it. */
    public static HubCa parse(byte[] derOrPem) throws CertificateException {
        X509Certificate c = certificate(derOrPem);
        String problem = problem(c);
        if (problem != null) throw new CertificateException(problem);
        return new HubCa(c, NameRules.parse(nameConstraints(c)));
    }

    /** Null if this certificate can be a hub CA, else why not, in words for the operator. */
    public static String problem(X509Certificate c) {
        if (c.getBasicConstraints() < 0) return "This is not a certificate authority.";
        if (c.getCriticalExtensionOIDs() == null
                || !c.getCriticalExtensionOIDs().contains(NAME_CONSTRAINTS_OID)) {
            return "This certificate is not limited to the school hub, so the tablet will not trust it.";
        }
        try {
            NameRules r = NameRules.parse(nameConstraints(c));
            if (!r.onlyLocal()) {
                return "This certificate could vouch for internet names, so the tablet will not trust it.";
            }
        } catch (IllegalArgumentException e) {
            return "This certificate's limits are not the ones a Masha'l hub uses.";
        }
        boolean[] usage = c.getKeyUsage();
        if (usage != null && (usage.length < 6 || !usage[5])) {
            return "This certificate cannot sign the hub's certificate.";
        }
        return null;
    }

    public byte[] der() {
        return encoded(cert);
    }

    public String pem() {
        String b64 = Base64.getMimeEncoder(64, new byte[] {'\n'}).encodeToString(der());
        return "-----BEGIN CERTIFICATE-----\n" + b64 + "\n-----END CERTIFICATE-----\n";
    }

    /**
     * A trust manager that trusts this hub CA and nothing else, with its name constraints
     * checked (see NameRules). The connection must still check the host name, as
     * HttpsURLConnection does by default.
     */
    public X509TrustManager trustManager() {
        return new X509TrustManager() {
            @Override
            public void checkClientTrusted(X509Certificate[] chain, String authType)
                    throws CertificateException {
                throw new CertificateException("not used for client certificates");
            }

            @Override
            public void checkServerTrusted(X509Certificate[] chain, String authType)
                    throws CertificateException {
                if (chain == null || !signed(chain, new Date())) {
                    throw new CertificateException("Not this tablet's hub.");
                }
            }

            @Override
            public X509Certificate[] getAcceptedIssuers() {
                return new X509Certificate[] {cert};
            }
        };
    }

    /** TLS that trusts only this hub, for the app's own checks (never for the WebView). */
    public SSLContext sslContext() throws GeneralSecurityException {
        SSLContext ctx = SSLContext.getInstance("TLS");
        ctx.init(null, new TrustManager[] {trustManager()}, null);
        return ctx;
    }

    /**
     * True if this CA signed the server's certificate chain and the chain is valid on the given
     * date. Name constraints are enforced by the PKIX validator.
     */
    public boolean signed(X509Certificate[] chain, Date at) {
        try {
            CertificateFactory cf = CertificateFactory.getInstance("X.509");
            // Leave out the CA itself if the server sent it along.
            X509Certificate[] path = Arrays.stream(chain)
                    .filter(c -> !c.equals(cert))
                    .toArray(X509Certificate[]::new);
            if (path.length == 0) return false;
            CertPath cp = cf.generateCertPath(Arrays.asList(path));
            // Name constraints on the anchor are checked by NameRules: Java's PKIX refuses them.
            if (!rules.allows(path[0])) return false;
            PKIXParameters params =
                    new PKIXParameters(Collections.singleton(new TrustAnchor(cert, null)));
            params.setRevocationEnabled(false);
            params.setDate(at);
            CertPathValidator.getInstance("PKIX").validate(cp, params);
            return true;
        } catch (GeneralSecurityException e) {
            return false;
        }
    }

    /** The NameConstraints value (DER), out of the OCTET STRING that wraps every extension. */
    static byte[] nameConstraints(X509Certificate c) {
        byte[] ext = c.getExtensionValue(NAME_CONSTRAINTS_OID);
        if (ext == null || ext.length < 2 || ext[0] != 0x04) return null;
        int len = ext[1] & 0xff;
        int start = 2;
        if (len > 0x7f) {
            int n = len & 0x7f;
            if (n < 1 || n > 3 || ext.length < 2 + n) return null;
            len = 0;
            for (int i = 0; i < n; i++) len = (len << 8) | (ext[2 + i] & 0xff);
            start = 2 + n;
        }
        if (start + len != ext.length) return null;
        return Arrays.copyOfRange(ext, start, ext.length);
    }

    static X509Certificate certificate(byte[] derOrPem) throws CertificateException {
        byte[] der = derOrPem;
        String text = new String(derOrPem, StandardCharsets.US_ASCII);
        int begin = text.indexOf("-----BEGIN CERTIFICATE-----");
        if (begin >= 0) {
            int end = text.indexOf("-----END CERTIFICATE-----", begin);
            if (end < 0) throw new CertificateException("Damaged certificate file.");
            String body = text.substring(begin + 27, end).replaceAll("\\s", "");
            try {
                der = Base64.getDecoder().decode(body);
            } catch (IllegalArgumentException e) {
                throw new CertificateException("Damaged certificate file.", e);
            }
        }
        CertificateFactory cf = CertificateFactory.getInstance("X.509");
        return (X509Certificate) cf.generateCertificate(new ByteArrayInputStream(der));
    }

    private static byte[] encoded(X509Certificate c) {
        try {
            return c.getEncoded();
        } catch (java.security.cert.CertificateEncodingException e) {
            throw new IllegalStateException(e);
        }
    }
}

package cameomcp;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/** A cursor is an offset, signed together with the query it belongs to (CL-ELM-002 B8, CL-REL-002 B3). */
final class Cursors {
    private final byte[] key = new byte[32];

    Cursors() {
        new SecureRandom().nextBytes(key);
    }

    String issue(List<String> query, int offset) {
        return offset + "." + Base64.getUrlEncoder().withoutPadding().encodeToString(sign(query, offset));
    }

    /** The offset to start at. {@code query} holds the route and every filter, null for one not given. */
    int offset(List<String> query, String cursor) {
        if (cursor == null) {
            return 0;
        }
        int dot = cursor.indexOf('.');
        if (dot > 0 && dot <= 9 && cursor.substring(0, dot).matches("[0-9]+")) {
            int offset = Integer.parseInt(cursor.substring(0, dot));
            if (MessageDigest.isEqual(issue(query, offset).getBytes(StandardCharsets.UTF_8),
                    cursor.getBytes(StandardCharsets.UTF_8))) {
                return offset;
            }
        }
        throw ApiError.invalid("cursor", "invalid");
    }

    private byte[] sign(List<String> query, int offset) {
        // As JSON, so that no two different filter sets give the same text.
        List<Object> parts = new ArrayList<>(query);
        parts.add(String.valueOf(offset));
        String bound = Json.write(parts);
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            return Arrays.copyOf(mac.doFinal(bound.getBytes(StandardCharsets.UTF_8)), 16);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }
}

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

/** A cursor is an offset or an element, signed together with the query it belongs to (CL-ELM-002 B8, CL-REL-002 B3, CL-ELM-004 B4). */
final class Cursors {
    private final byte[] key = new byte[32];

    Cursors() {
        new SecureRandom().nextBytes(key);
    }

    String issue(List<String> query, int offset) {
        return offset + "." + signature(query, String.valueOf(offset));
    }

    /** A cursor that names the last element that was looked at. */
    String issueAfter(List<String> query, String id) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(id.getBytes(StandardCharsets.UTF_8))
                + "." + signature(query, id);
    }

    /** The ID of the element to go on after, or null at the start. */
    String after(List<String> query, String cursor) {
        if (cursor == null) {
            return null;
        }
        try {
            String id = new String(Base64.getUrlDecoder().decode(cursor.substring(0, Math.max(0, cursor.indexOf('.')))),
                    StandardCharsets.UTF_8);
            if (isSame(issueAfter(query, id), cursor)) {
                return id;
            }
        } catch (IllegalArgumentException e) {
            // Not one of ours.
        }
        throw ApiError.invalid("cursor", "invalid");
    }

    private static boolean isSame(String issued, String given) {
        return MessageDigest.isEqual(issued.getBytes(StandardCharsets.UTF_8), given.getBytes(StandardCharsets.UTF_8));
    }

    /** The offset to start at. {@code query} holds the route and every filter, null for one not given. */
    int offset(List<String> query, String cursor) {
        if (cursor == null) {
            return 0;
        }
        int dot = cursor.indexOf('.');
        if (dot > 0 && dot <= 9 && cursor.substring(0, dot).matches("[0-9]+")) {
            int offset = Integer.parseInt(cursor.substring(0, dot));
            if (isSame(issue(query, offset), cursor)) {
                return offset;
            }
        }
        throw ApiError.invalid("cursor", "invalid");
    }

    private String signature(List<String> query, String place) {
        // As JSON, so that no two different filter sets give the same text.
        List<Object> parts = new ArrayList<>(query);
        parts.add(place);
        String bound = Json.write(parts);
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            return Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(Arrays.copyOf(mac.doFinal(bound.getBytes(StandardCharsets.UTF_8)), 16));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }
}

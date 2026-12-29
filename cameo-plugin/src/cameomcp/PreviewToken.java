package cameomcp;

import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/**
 * Ties a delete to its preview (CL-ELM-003 B14): a keyed hash of the project and of everything that would go. The key is
 * random and new at every start, so only a preview gives a valid token, and nothing has to be remembered.
 */
final class PreviewToken {
    private static final byte[] KEY = new byte[32];

    static {
        new SecureRandom().nextBytes(KEY);
    }

    private PreviewToken() {
    }

    /** @param plan everything that would go, the target first; also what a preview does not show */
    static String of(Model model, List<Element> plan) {
        List<Object> seen = new ArrayList<>();
        seen.add(ProjectIds.of(model.project));
        for (Element element : plan) {
            Element owner = element.getOwner();
            seen.add(Json.object("id", element.getID(), "type", model.type(element), "name", Model.name(element),
                    "owner", owner == null ? null : owner.getID()));
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(KEY, "HmacSHA256"));
            return HexFormat.of().formatHex(mac.doFinal(Json.write(seen).getBytes(StandardCharsets.UTF_8)));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);          // every JDK has it
        }
    }

    static boolean matches(String token, Model model, List<Element> plan) {
        return MessageDigest.isEqual(token.getBytes(StandardCharsets.UTF_8),
                of(model, plan).getBytes(StandardCharsets.UTF_8));
    }
}

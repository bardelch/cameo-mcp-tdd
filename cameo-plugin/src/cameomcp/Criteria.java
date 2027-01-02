package cameomcp;

import com.nomagic.magicdraw.core.ProjectUtilities;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import org.w3c.dom.Document;
import org.w3c.dom.NamedNodeMap;
import org.w3c.dom.Node;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

import java.io.IOException;
import java.io.StringReader;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;

/**
 * Whether Cameo may evaluate a criterion of a matrix (CL-MTX-003 B2). A criterion is an expression, written as XML, and may be somebody else's.
 * These are lists of what is allowed: whatever is not on them is refused.
 */
final class Criteria {
    private static final String INSTANCE = XMLConstants.W3C_XML_SCHEMA_INSTANCE_NS_URI;
    private static final String RELATION = "dslRelationExpressionSpecification";
    private static final Set<String> DIRECT = Set.of("callExpressionSpecification", "lookupExpressionSpecification", RELATION,
            "taggedValues", "entry", "value", "argument", "expression");
    private static final Set<String> HARMLESS = Set.of("relationExpressionSpecification", "lambdaExpressionSpecification", "unionExpressionSpecification",
            "booleanExpressionSpecification", "propertyExpressionSpecification", "umlProperty", "parameter", "body", "property", "element");
    private static final Set<String> ATTRIBUTES = Set.of("symbol", "stereotype", "metaclass", "includeSubtypes", "direction", "key", "name", "type", "ordered",
            "unique", "multiple", "value", "property", "element");
    private static final Set<String> KEYS = Set.of("name", "SIMPLE_UNION", "pathIcon");
    private static final String RUNS = "interpretElementExpressionSpecification";
    private static final String NAMED = "elementExpressionSpecification";

    private Criteria() {
    }

    /** It is what Cameo writes for Satisfy: one relation, of SysML's own stereotype, between a row and a column. It runs nothing and follows nothing. */
    static boolean isDirect(Model model, String criterion) {
        List<Node> nodes = nodes(criterion);
        if (nodes == null || !nodes.stream().allMatch(node -> isBare(node) && words(node).stream().allMatch(DIRECT::contains))) {
            return false;
        }
        List<Node> relations = nodes.stream().filter(node -> words(node).contains(RELATION)).toList();
        return relations.size() == 1 && isSatisfy(model, relations.get(0))
                && nodes.stream().allMatch(node -> node == relations.get(0) || node.getAttributes().getNamedItem("stereotype") == null);
    }

    private static boolean isSatisfy(Model model, Node relation) {
        Node id = relation.getAttributes().getNamedItem("stereotype");
        return id != null && model.find(id.getNodeValue()) instanceof Stereotype found && "Satisfy".equals(found.getName())
                && ProjectUtilities.isStandardSystemProfile(ProjectUtilities.getProject(found));
    }

    /** It holds only kinds of expression that are known to be harmless, and runs nothing but Cameo's own. */
    static boolean isSafe(Model model, String criterion) {
        List<Node> nodes = nodes(criterion);
        return nodes != null && nodes.stream().allMatch(node -> isBare(node) && words(node).stream().allMatch(word -> DIRECT.contains(word) || HARMLESS.contains(word)
                || word.equals(RUNS) || word.equals(NAMED) && isCameos(model, node)));
    }

    private static boolean isCameos(Model model, Node node) {
        Node id = node.getAttributes().getNamedItem("element");
        Element named = id == null ? null : model.find(id.getNodeValue());
        return named != null && ProjectUtilities.isStandardSystemProfile(ProjectUtilities.getProject(named));
    }

    /** It has no attribute, text or entry that is not known. */
    private static boolean isBare(Node node) {
        NamedNodeMap attributes = node.getAttributes();
        for (int i = 0; i < attributes.getLength(); i++) {
            Node one = attributes.item(i);
            String space = one.getNamespaceURI();
            if (!XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(space)
                    && !(space == null ? ATTRIBUTES.contains(one.getLocalName()) : space.equals(INSTANCE) && one.getLocalName().equals("type"))) {
                return false;
            }
        }
        for (Node child = node.getFirstChild(); child != null; child = child.getNextSibling()) {
            if (child.getNodeType() != Node.ELEMENT_NODE && child.getNodeType() != Node.COMMENT_NODE && !child.getTextContent().isBlank()
                    && !"value".equals(node.getLocalName())) {
                return false;
            }
        }
        if (!"entry".equals(node.getLocalName())) {
            return true;
        }
        Node key = attributes.getNamedItem("key");
        return key != null && KEYS.contains(key.getNodeValue()) && (!key.getNodeValue().equals("pathIcon") || isPlainData(node.getTextContent()));
    }

    /** A stream of stored Java objects with one block of bytes and no object: Cameo may unpack it, and an object could bring code along. */
    private static boolean isPlainData(String stored) {
        List<String> bytes = List.of(stored.strip().split(" "));
        if (bytes.size() < 6 || !bytes.stream().allMatch(one -> one.matches("[0-9a-f]{1,2}"))) {
            return false;
        }
        List<Integer> read = bytes.stream().map(one -> Integer.parseInt(one, 16)).toList();
        return read.subList(0, 5).equals(List.of(0xac, 0xed, 0, 5, 0x77)) && read.size() == 6 + read.get(5);
    }

    /** The name of an XML element, and its xsi:type if it has one. */
    private static List<String> words(Node node) {
        List<String> words = new ArrayList<>(List.of(String.valueOf(node.getLocalName())));
        NamedNodeMap attributes = node.getAttributes();
        Node type = attributes.getNamedItemNS(INSTANCE, "type");
        if (type != null) {
            words.add(type.getNodeValue());
        }
        return words;
    }

    /** Every XML element, or null if it cannot be read. */
    private static List<Node> nodes(String criterion) {
        try {
            DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
            factory.setNamespaceAware(true);
            factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
            factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            factory.setXIncludeAware(false);
            factory.setExpandEntityReferences(false);
            DocumentBuilder builder = factory.newDocumentBuilder();
            builder.setErrorHandler(null);
            Document document = builder.parse(new InputSource(new StringReader(criterion)));
            List<Node> nodes = new ArrayList<>(List.of((Node) document.getDocumentElement()));
            for (int i = 0; i < nodes.size(); i++) {
                for (Node child = nodes.get(i).getFirstChild(); child != null; child = child.getNextSibling()) {
                    if (child.getNodeType() == Node.ELEMENT_NODE) {
                        nodes.add(child);
                    }
                }
            }
            return nodes;
        } catch (ParserConfigurationException | SAXException | IOException e) {
            return null;
        }
    }
}

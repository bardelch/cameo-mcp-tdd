package cameomcp;

import java.util.List;
import java.util.Map;
import java.util.Set;

/** The kinds of diagram: who may own one, and what it shows where (CL-DGM-001, CL-DGM-002, CL-DGM-010, CL-DGM-011 B2, 5.10). */
final class DiagramTypes {
    static final String BDD = "BDD";
    static final Set<String> FEATURES = Set.of("Property", "Port");

    /** Our tokens with Cameo's names for them, in the order of the contract. */
    private static final Map<String, Object> IN_CAMEO = Json.object(
            BDD, "SysML Block Definition Diagram",
            "IBD", "SysML Internal Block Diagram",
            "RequirementDiagram", "Requirement Diagram",
            "ParametricDiagram", "SysML Parametric Diagram",
            "PackageDiagram", "SysML Package Diagram",
            "ClassDiagram", "Class Diagram",
            "ComponentDiagram", "Component Diagram",
            "CompositeStructureDiagram", "Composite Structure Diagram",
            "DeploymentDiagram", "Deployment Diagram",
            "ObjectDiagram", "Object Diagram",
            "ProfileDiagram", "Profile Diagram",
            "ActivityDiagram", "SysML Activity Diagram",
            "StateMachineDiagram", "SysML State Machine Diagram",
            "UseCaseDiagram", "SysML Use Case Diagram",
            "SequenceDiagram", "SysML Sequence Diagram");
    /** Cameo would load SysML into a project without it. */
    private static final Set<String> SYSML = Set.of(BDD, "IBD", "RequirementDiagram", "ParametricDiagram", "PackageDiagram");
    /** They show the inside of the element that owns them. */
    private static final Set<String> INSIDES = Set.of("IBD", "ParametricDiagram", "CompositeStructureDiagram");

    private static final Set<String> PACKAGES = Set.of("Model", "Package", "Profile");
    /** Not for a BDD, where Cameo decides (CL-DGM-001 B3). */
    private static final Map<String, Set<String>> OWNERS = Map.ofEntries(
            Map.entry("IBD", Set.of("Block", "Class")),
            Map.entry("ParametricDiagram", Set.of("Block", "Class", "ConstraintBlock")),
            Map.entry("CompositeStructureDiagram", Set.of("Block", "Class", "Component")),
            Map.entry("ProfileDiagram", Set.of("Profile")),
            Map.entry("RequirementDiagram", PACKAGES),
            Map.entry("PackageDiagram", PACKAGES),
            Map.entry("ClassDiagram", PACKAGES),
            Map.entry("ComponentDiagram", PACKAGES),
            Map.entry("DeploymentDiagram", PACKAGES),
            Map.entry("ObjectDiagram", PACKAGES),
            Map.entry("ActivityDiagram", Set.of("Activity")),
            Map.entry("StateMachineDiagram", Set.of("StateMachine")),
            Map.entry("UseCaseDiagram", PACKAGES),
            Map.entry("SequenceDiagram", Set.of("Interaction")));

    private static final Set<String> NEARLY_ALL = Set.of("Activity", "Actor", "Block", "Class", "Component", "ConstraintBlock",
            "DataType", "Enumeration", "Interface", "InterfaceBlock", "Package", "Requirement", "Signal", "StateMachine",
            "UseCase", "ValueType");
    private static final Map<String, Set<String>> DIRECTLY = Map.ofEntries(
            Map.entry(BDD, Set.of("Block", "InterfaceBlock", "ConstraintBlock", "ValueType")),
            Map.entry("IBD", FEATURES),
            Map.entry("ParametricDiagram", FEATURES),
            Map.entry("CompositeStructureDiagram", FEATURES),
            Map.entry("RequirementDiagram", NEARLY_ALL),
            Map.entry("PackageDiagram", NEARLY_ALL),
            Map.entry("ClassDiagram",
                    Set.of("Class", "Component", "DataType", "Enumeration", "Interface", "Package", "Signal")),
            Map.entry("ComponentDiagram", Set.of("Class", "Component", "Interface", "Package")),
            Map.entry("DeploymentDiagram", Set.of("Artifact", "Component", "Device", "ExecutionEnvironment", "Node")),
            Map.entry("ObjectDiagram", Set.of("InstanceSpecification")),
            Map.entry("ProfileDiagram", Set.of("DataType", "Enumeration", "Stereotype")),
            Map.entry("ActivityDiagram", Behaviors.NODES),
            Map.entry("StateMachineDiagram", Behaviors.STATES),
            Map.entry("UseCaseDiagram", Set.of("Actor", "Block", "Class", "Component", "UseCase")),
            Map.entry("SequenceDiagram", Set.of("Lifeline")));
    private static final Set<String> PORT = Set.of("Port");
    private static final Set<String> CASE = Set.of("UseCase");
    /** Diagram, then the type of the outer shape's element. */
    private static final Map<String, Map<String, Set<String>>> INSIDE = Map.of(
            "IBD", Map.of("Property", FEATURES),
            "ParametricDiagram", Map.of("Property", FEATURES),
            "CompositeStructureDiagram", Map.of("Property", FEATURES),
            BDD, Map.of("Block", PORT, "InterfaceBlock", PORT),
            "ClassDiagram", Map.of("Class", PORT, "Component", PORT),
            "ComponentDiagram", Map.of("Class", PORT, "Component", PORT),
            "PackageDiagram", Map.of("Package", NEARLY_ALL),
            "ActivityDiagram", Map.of("ActivityPartition", Behaviors.NODES, "CallBehaviorAction", Behaviors.PINS, "OpaqueAction", Behaviors.PINS),
            "StateMachineDiagram", Map.of("State", Behaviors.STATES),
            "UseCaseDiagram", Map.of("Block", CASE, "Class", CASE, "Component", CASE));

    private DiagramTypes() {
    }

    static List<String> all(int version) {
        return version < 7 ? List.of(BDD)
                : IN_CAMEO.keySet().stream().filter(token -> version >= 8 || !Behaviors.TYPES.contains(token)).toList();
    }

    static boolean isKnown(String token) {
        return all(Api.VERSION).contains(token);
    }

    static String inCameo(String token) {
        return (String) IN_CAMEO.get(token);
    }

    /** Our token, or Cameo's own name for a type that has none in this version (CL-DGM-001 B5). */
    static String token(String inCameo) {
        return all(Api.VERSION).stream().filter(token -> inCameo(token).equals(inCameo)).findFirst().orElse(inCameo);
    }

    static boolean needsSysml(String token) {
        return SYSML.contains(token) || Behaviors.TYPES.contains(token);
    }

    static boolean showsInside(String token) {
        return INSIDES.contains(token);
    }

    static boolean canOwn(String token, String parentType) {
        return token.equals(BDD) || OWNERS.get(token).contains(parentType);
    }

    /** {@code outerType} is null directly on the diagram. */
    static boolean canShow(String token, String outerType, String elementType) {
        Set<String> shown = outerType == null ? DIRECTLY.get(token)
                : INSIDE.getOrDefault(token, Map.of()).get(outerType);
        return shown != null && shown.contains(elementType);
    }

    /** Somewhere on it, directly or inside another shape. */
    static boolean canShow(String token, String elementType) {
        return canShow(token, null, elementType) || Api.VERSION >= 7
                && INSIDE.getOrDefault(token, Map.of()).values().stream().anyMatch(shown -> shown.contains(elementType));
    }
}

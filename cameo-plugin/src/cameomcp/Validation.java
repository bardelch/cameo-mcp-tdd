package cameomcp;

import com.nomagic.magicdraw.annotation.Annotation;
import com.nomagic.magicdraw.core.ProjectUtilities;
import com.nomagic.magicdraw.validation.RuleViolationResult;
import com.nomagic.magicdraw.validation.ValidationHelper;
import com.nomagic.magicdraw.validation.ValidationRunData;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SortedMap;
import java.util.TreeMap;

/** Cameo's own validation (CL-VAL-001, CL-VAL-002). */
final class Validation {
    private static final List<String> SEVERITIES =
            List.of(Annotation.DEBUG, Annotation.INFO, Annotation.WARNING, Annotation.ERROR, Annotation.FATAL);

    private Validation() {
    }

    record Query(int limit, String cursor) {
    }

    record Run(String projectId, String suiteId, String scopeId, String severity, int limit) {
    }

    static Query query(byte[] body) {
        Map<?, ?> map = Requests.reading(body, Set.of("limit", "cursor"));
        return new Query(Requests.limit(map), Requests.cursor(map));
    }

    static Run request(byte[] body) {
        Map<?, ?> map = Requests.changing(body, Set.of("project_id", "suite_id", "scope_id", "minimum_severity", "limit"));
        String suiteId = Requests.required(map, "suite_id");
        String scopeId = Requests.optional(map, "scope_id");
        Object severity = map.containsKey("minimum_severity") ? map.get("minimum_severity") : Annotation.DEBUG;
        if (!(severity instanceof String least)) {
            throw ApiError.invalid("minimum_severity", "wrong_type");
        }
        if (!SEVERITIES.contains(least)) {
            throw ApiError.invalid("minimum_severity", "not_allowed");
        }
        return new Run(Requests.required(map, "project_id"), suiteId, scopeId, least, Requests.limit(map));
    }

    /** Every suite of the open model and of what it uses, by ID (CL-VAL-001 B1). */
    private static SortedMap<String, Package> suites(Model model) {
        SortedMap<String, Package> suites = new TreeMap<>(Model::codePointOrder);
        for (Object one : new ArrayList<>(StereotypesHelper.getAllStereotypes(model.project))) {
            if (one instanceof Stereotype stereotype && marksASuite(stereotype, new HashSet<>())) {
                for (Object marked : new ArrayList<>(StereotypesHelper.getStereotypedElements(stereotype))) {
                    if (marked instanceof Package suite) {
                        suites.put(suite.getID(), suite);
                    }
                }
            }
        }
        return suites;
    }

    /** Is it validationSuite of the Validation Profile, or does it specialize it? */
    private static boolean marksASuite(Classifier stereotype, Set<Object> seen) {
        if (!seen.add(stereotype)) {
            return false;
        }
        return "UML Standard Profile::Validation Profile::validationSuite".equals(path(stereotype))
                || stereotype.getGeneral().stream().anyMatch(general -> marksASuite(general, seen));
    }

    /** Names from the outside in, without the root. */
    private static String path(Element element) {
        List<String> names = new ArrayList<>();
        for (Element e = element; e != null && e.getOwner() != null; e = e.getOwner()) {
            names.add(0, String.valueOf(Model.name(e)));
        }
        return String.join("::", names);
    }

    static List<Map<String, Object>> list(Model model) {
        List<Map<String, Object>> list = new ArrayList<>();
        suites(model).forEach((id, suite) ->
                list.add(Json.object("id", id, "name", Model.name(suite), "qualified_name", path(suite))));
        return list;
    }

    /**
     * On the EDT, where Cameo was seen to run a suite. The scripts in a suite run with it, so one that did not come with
     * Cameo needs the switch: whoever made the model may not be whoever opened it (B5).
     */
    static Map<String, Object> run(Run request, Switches switches) {
        Model model = Model.open(request.projectId());
        Package suite = suites(model).get(request.suiteId());
        if (suite == null) {
            throw ApiError.suiteNotFound(request.suiteId());
        }
        if (!isCameosOwn(suite)) {
            switches.require(Switches.MODEL_SUITES);
        }
        Element scope = request.scopeId() == null ? model.root : Writes.found(model, request.scopeId());
        ValidationRunData data = new ValidationRunData(suite, List.of(scope),
                Annotation.getSeverityLevel(model.project, request.severity()), true);
        data.setEnableSettingsDialog(false);
        data.setAddElementsRecursively(true);
        List<Map<String, Object>> findings = new ArrayList<>();
        for (RuleViolationResult one : ValidationHelper.validate(data, "Cameo MCP Bridge", null)) {
            if (!one.isIgnored()) {
                findings.add(describe(one));
            }
        }
        findings.sort(Comparator.<Map<String, Object>>comparingInt(f -> -SEVERITIES.indexOf(f.get("severity")))
                .thenComparing(by("element_id")).thenComparing(by("rule_id")).thenComparing(by("message")));
        boolean truncated = findings.size() > request.limit();
        return Json.object("suite_id", request.suiteId(), "scope_id", scope.getID(), "finding_count", findings.size(),
                "findings", truncated ? new ArrayList<>(findings.subList(0, request.limit())) : findings,
                "truncated", truncated);
    }

    /** Only what Cameo itself says is one of its standard profiles. In doubt it is not. */
    private static boolean isCameosOwn(Package suite) {
        return ProjectUtilities.isElementInAttachedProject(suite) && ProjectUtilities.getProject(suite) != null
                && ProjectUtilities.isStandardSystemProfile(ProjectUtilities.getProject(suite));
    }

    private static Map<String, Object> describe(RuleViolationResult one) {
        String message = one.getErrorMessage();
        if (message == null || message.isEmpty()) {
            message = one.getAnnotation().getText();
        }
        return Json.object("severity", one.getAnnotation().getSeverity().getName(), "message", message == null ? "" : message,
                "rule_id", one.getRule() == null ? null : one.getRule().getID(),
                "rule_name", one.getRule() == null ? null : Model.name(one.getRule()),
                "element_id", one.getElement() == null ? null : one.getElement().getID());
    }

    private static Comparator<Map<String, Object>> by(String field) {
        return (a, b) -> Model.codePointOrder(a.get(field) == null ? "" : (String) a.get(field),
                b.get(field) == null ? "" : (String) b.get(field));
    }
}

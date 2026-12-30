package testplugin;

import com.nomagic.magicdraw.annotation.Annotation;
import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.core.ProjectUtilities;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.magicdraw.validation.RuleViolationResult;
import com.nomagic.magicdraw.validation.ValidationHelper;
import com.nomagic.magicdraw.validation.ValidationRunData;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** CL-VAL-001 and CL-VAL-002. */
final class Checking {
    private static final String SUITE = "UML Standard Profile::Validation Profile::validationSuite";
    private static final List<String> SEVERITIES = List.of("debug", "info", "warning", "error", "fatal");

    private final Editing editing;

    Checking(Editing editing) {
        this.editing = editing;
    }

    private static boolean isSuite(Classifier stereotype, int depth) {
        return stereotype.getQualifiedName().equals(SUITE)
                || depth < (Faults.on("val_only_plain_suites") ? 0 : Faults.on("val_only_direct_kinds") ? 1 : 20)
                        && stereotype.getGeneral().stream().anyMatch(g -> isSuite(g, depth + 1));
    }

    private static Map<String, Element> all(Project project) {
        Map<String, Element> found = new TreeMap<>();
        for (Stereotype s : StereotypesHelper.getAllStereotypes(project)) {
            if (isSuite(s, 0)) {
                StereotypesHelper.getStereotypedElements(s).stream().filter(e -> e instanceof Package).forEach(e -> found.put(e.getID(), e));
            }
        }
        return found;
    }

    Object suites(byte[] raw) throws Exception {
        Elements.Request request = new Elements.Request(raw, "limit", "cursor");
        int limit = request.limit();
        String cursor = request.cursor();
        Project project = Elements.openProject();
        List<Map<String, Object>> list = new ArrayList<>();
        for (Element e : (Faults.on("val_lists_in_a_turn") ? Writes.turn(project, () -> all(project)) : all(project)).values()) {
            Map<String, Object> one = new LinkedHashMap<>();
            one.put("id", e.getID());
            one.put("name", Elements.nameOf(e));
            one.put("qualified_name", ((Package) e).getQualifiedName());
            list.add(one);
        }
        return Elements.page(list, limit, cursor, "suites");
    }

    Object run(byte[] raw) throws Exception {
        Elements.Request request = Elements.Request.changing(raw, "suite_id", "scope_id", "minimum_severity", "limit");
        String suiteId = request.text("suite_id", true);
        String scopeId = request.text("scope_id", false);
        Object least = request.body.getOrDefault("minimum_severity", "debug");
        if (!(least instanceof String)) {
            throw ApiError.invalid("wrong_type", "minimum_severity");
        }
        if (!SEVERITIES.contains(least)) {
            throw ApiError.invalid("not_allowed", "minimum_severity");
        }
        int limit = request.limit();
        Project project = request.project();
        return Writes.turn(project, () -> {
            if (com.nomagic.magicdraw.core.Application.getInstance().getProject() != project) {
                throw new ApiError(409, "PROJECT_CHANGED");
            }
            Element suite = all(project).get(suiteId);
            if (suite == null) {
                throw new ApiError(404, "SUITE_NOT_FOUND", "suite_id", suiteId);
            }
            if (!Faults.on("val_checks_after_running")) {
                refuseOthers(suite);
            }
            Element scope = scopeId == null ? project.getPrimaryModel() : Elements.mustFind(project, scopeId);
            if (Faults.on("val_in_a_session")) {
                SessionManager.getInstance().createSession(project, "Cameo MCP Bridge");
            }
            Collection<RuleViolationResult> results = validate(project, (Package) suite, scope, (String) least);
            if (Faults.on("val_in_a_session")) {
                SessionManager.getInstance().closeSession(project);
            }
            refuseOthers(suite);
            return reply(suite, scope, results, limit);
        }, Faults.on("val_waits_longer") ? 35 : 25);
    }

    /** B5 */
    private void refuseOthers(Element suite) {
        boolean cameos = ProjectUtilities.isStandardSystemProfile(ProjectUtilities.getProject(suite));
        if (Faults.on("val_trusts_used_projects")) {
            cameos = ProjectUtilities.isElementInAttachedProject(suite);
        }
        if (Faults.on("val_trusts_known_stereotypes")) {
            cameos = StereotypesHelper.getStereotypes(suite).stream().anyMatch(s -> s.getQualifiedName().startsWith("UML Standard Profile::"));
        }
        if (!cameos && !Boolean.TRUE.equals(editing.switches().get("model_suites")) && !Faults.on("val_runs_any_suite")) {
            throw new ApiError(403, "SWITCHED_OFF", "switch", "model_suites");
        }
    }

    private static Collection<RuleViolationResult> validate(Project project, Package suite, Element scope, String least) {
        ValidationRunData data = new ValidationRunData(suite, List.of(scope), Annotation.getSeverityLevel(project, least), true);
        data.setAddElementsRecursively(true);
        data.setEnableSettingsDialog(Faults.on("val_offers_the_settings"));
        return ValidationHelper.validate(data, "Cameo MCP Bridge", null);
    }

    private static Object reply(Element suite, Element scope, Collection<RuleViolationResult> results, int limit) {
        List<Map<String, Object>> findings = new ArrayList<>();
        for (RuleViolationResult r : results) {
            if (r.isIgnored() && !Faults.on("val_keeps_ignored")) {
                continue;
            }
            if ((r.getRule() == null || r.getElement() == null) && Faults.on("val_drops_findings_about_nothing")) {
                continue;
            }
            Map<String, Object> one = new LinkedHashMap<>();
            one.put("severity", r.getAnnotation().getSeverity().getName());
            one.put("message", r.getErrorMessage());
            one.put("rule_id", r.getRule() == null ? null : r.getRule().getID());
            one.put("rule_name", r.getRule() == null ? null : r.getRule().getName());
            one.put("element_id", r.getElement() == null ? null : r.getElement().getID());
            findings.add(one);
        }
        findings.sort(Comparator.<Map<String, Object>>comparingInt(f -> SEVERITIES.size() - SEVERITIES.indexOf(f.get("severity")))
                .thenComparing(f -> f.get("element_id") == null ? "" : (String) f.get("element_id"))
                .thenComparing(f -> f.get("rule_id") == null ? "" : (String) f.get("rule_id")).thenComparing(f -> (String) f.get("message")));
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("suite_id", suite.getID());
        data.put("scope_id", scope.getID());
        data.put("finding_count", findings.size());
        data.put("findings", findings.subList(0, Math.min(limit, findings.size())));
        data.put("truncated", findings.size() > limit);
        return data;
    }
}

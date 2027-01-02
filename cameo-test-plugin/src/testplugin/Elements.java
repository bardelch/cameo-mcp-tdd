package testplugin;

import com.nomagic.magicdraw.core.Application;
import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PackageImport;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Extension;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ExtensionEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine;
import com.nomagic.uml2.impl.ElementsFactory;
import java.math.BigInteger;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collection;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/** CL-PRJ-001 and CL-ELM-001 to CL-ELM-003. */
final class Elements {
    static final String[] TYPES = types(TestPlugin.API >= 8,
        "Package", "Profile", "Stereotype", "Class", "Block", "Property", "FlowProperty", "Port", "Interface", "Activity",
        "UseCase", "Actor", "StateMachine", "Region", "State", "Pseudostate", "InitialState", "Requirement", "InterfaceBlock",
        "ConstraintBlock", "ValueType", "DataType", "Signal", "Enumeration", "Component", "Comment", "Constraint",
        "CallBehaviorAction", "OpaqueAction", "ActivityPartition", "InitialNode", "ActivityFinalNode", "FlowFinalNode",
        "DecisionNode", "MergeNode", "ForkNode", "JoinNode", "InputPin", "OutputPin", "Operation");
    private static final Map<String, String> SYSML = Map.of("Block", "Class", "Requirement", "Class", "InterfaceBlock", "Class",
            "ConstraintBlock", "Class", "ValueType", "DataType", "FlowProperty", "Property");
    private static final List<String> PROTECTED = List.of("UML Standard Profile::Validation Profile::",
            "UML Standard Profile::MagicDraw Profile::DSL Customization::");
    private static final int PREVIEW_LIMIT = 500;
    private static final Map<Project, String> PROJECT_IDS = new java.util.WeakHashMap<>();

    static final class Request {
        final Map<String, Object> body;

        /** G-014: an object, and no field but these; the alphabetically first unknown one is reported. */
        Request(byte[] raw, String... allowed) {
            this(false, raw, allowed);
        }

        /** G-023: a request that may change something names its project, before any other field. */
        static Request changing(byte[] raw, String... allowed) {
            return new Request(true, raw, allowed);
        }

        private Request(boolean changing, byte[] raw, String... allowed) {
            Object parsed;
            try {
                parsed = Json.parse(StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(raw)).toString());
            } catch (IllegalArgumentException | java.nio.charset.CharacterCodingException e) {
                throw ApiError.invalid("not_a_json_object");
            }
            if (!(parsed instanceof Map)) {
                throw ApiError.invalid("not_a_json_object");
            }
            if (!storable(parsed)) {
                throw ApiError.invalid("invalid_character");
            }
            body = new LinkedHashMap<>();
            ((Map<?, ?>) parsed).forEach((k, v) -> body.put((String) k, v));
            TreeSet<String> unknown = new TreeSet<>(body.keySet());
            unknown.removeAll(Arrays.asList(allowed));
            if (changing) {
                text("project_id", true);
                unknown.remove("project_id");
            }
            if (!unknown.isEmpty()) {
                throw ApiError.invalid("unknown", unknown.first());
            }
        }

        /** The last check of the body, such as "nothing to set", comes before the project's. */
        Project projectAfter(Runnable check) {
            Object projectId = body.get("project_id");
            check.run();
            body.put("project_id", projectId);
            Project project = project();
            body.remove("project_id");
            return project;
        }

        Project project() {
            Project project = openProject();
            if (!projectId(project).equals(body.get("project_id")) && !Faults.on("writes_to_any_project")) {
                throw new ApiError(409, "PROJECT_CHANGED");
            }
            return project;
        }

        /** G-022 */
        private static boolean storable(Object value) {
            if (value instanceof Map) {
                return storable(new ArrayList<>(((Map<?, ?>) value).keySet())) && storable(new ArrayList<>(((Map<?, ?>) value).values()));
            }
            if (value instanceof List) {
                return ((List<?>) value).stream().allMatch(Request::storable);
            }
            return !(value instanceof String) || ((String) value).codePoints().noneMatch(c -> c < 0x20 && "\t\n\r".indexOf(c) < 0
                    || c >= 0xD800 && c <= 0xDFFF || c == 0xFFFE || c == 0xFFFF);
        }

        /** G-031 */
        String stored(String field, boolean required, boolean formatting) {
            return Stored.of(text(field, required), formatting, field);
        }

        String text(String field, boolean required) {
            if (!body.containsKey(field)) {
                if (required) {
                    throw ApiError.invalid("missing", field);
                }
                return null;
            }
            if (!(body.get(field) instanceof String)) {
                throw ApiError.invalid("wrong_type", field);
            }
            String value = (String) body.get(field);
            if (value.isBlank()) {
                throw ApiError.invalid("blank", field);
            }
            return value;
        }

        int limit() {
            return number("limit", 100, 500);
        }

        int number(String field, int otherwise, int most) {
            if (!body.containsKey(field)) {
                return otherwise;
            }
            if (!(body.get(field) instanceof BigInteger)) {
                throw ApiError.invalid("wrong_type", field);
            }
            BigInteger asked = (BigInteger) body.get(field);
            if (asked.signum() <= 0 || asked.compareTo(BigInteger.valueOf(most)) > 0) {
                throw ApiError.invalid("out_of_range", field);
            }
            return asked.intValue();
        }

        String cursor() {
            Object cursor = body.get("cursor");
            if (cursor != null && !(cursor instanceof String)) {
                throw ApiError.invalid("wrong_type", "cursor");
            }
            return (String) cursor;
        }
    }

    // ---- reading
    static Project openProject() {
        Project project = Application.getInstance().getProject();
        if (project == null) {
            throw new ApiError(409, "NO_ACTIVE_PROJECT");
        }
        return project;
    }

    /** G-023: random, and the same for as long as the project is open. */
    static synchronized String projectId(Project project) {
        return Faults.on("root_id_is_the_project_id") ? project.getPrimaryModel().getID()
                : PROJECT_IDS.computeIfAbsent(project, p -> java.util.UUID.randomUUID().toString());
    }

    Object project() {
        Project project = openProject();
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("name", project.getName());
        data.put("file_path", project.getFileName());
        data.put("root_model_id", project.getPrimaryModel().getID());
        data.put("project_id", projectId(project));
        return data;
    }

    /** CL-ELM-002 B13: Cameo's own bookkeeping. */
    static boolean isBookkeeping(Element e) {
        if (Faults.on("lists_bookkeeping")) {
            return false;
        }
        return e instanceof TaggedValue || e instanceof ValueSpecification || e instanceof PackageImport
                || e instanceof ProfileApplication || e instanceof ConnectorEnd || e instanceof Extension || e instanceof ExtensionEnd
                || e instanceof Property && ((Property) e).getAssociation() instanceof Extension
                || e instanceof Comment && (Faults.on("hides_every_comment") || ((Comment) e).getAnnotatedElement().contains(e.getOwner()));
    }

    static Element find(Project project, String id) {
        com.nomagic.magicdraw.uml.BaseElement found = project.getElementByID(id);        // it also finds shapes
        return !(found instanceof Element) || isBookkeeping((Element) found) ? null : (Element) found;
    }

    static Element mustFind(Project project, String id) {
        Element e = find(project, id);
        if (e == null) {
            throw new ApiError(404, "ELEMENT_NOT_FOUND", "id", id);
        }
        return e;
    }

    static List<Element> children(Element e) {
        List<Element> out = new ArrayList<>(e.getOwnedElement());
        out.removeIf(Elements::isBookkeeping);
        return out;
    }

    static List<String> stereotypes(Element e) {
        List<String> names = new ArrayList<>();
        StereotypesHelper.getStereotypes(e).forEach(s -> names.add(s.getName()));
        if (!Faults.on("elm_stereotypes_as_applied")) {
            names.sort(null);
        }
        return names;
    }

    static String typeOf(Element e) {
        String kind = e.eClass().getName();
        for (String name : stereotypes(e)) {
            if (kind.equals(SYSML.get(name))) {
                return name;
            }
        }
        return kind;
    }

    static String nameOf(Element e) {
        return e instanceof NamedElement ? ((NamedElement) e).getName() : Faults.on("empty_name_for_unnamed") ? "" : null;
    }

    private static Map<String, Object> describe(Element e) {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", e.getID());
        data.put("type", typeOf(e));
        data.put("name", nameOf(e));
        data.put("parent_id", e.getOwner() == null ? null : e.getOwner().getID());
        data.put("applied_stereotypes", stereotypes(e));
        return data;
    }

    Object get(String id) {
        return describe(mustFind(openProject(), id));
    }

    Object query(byte[] raw) {
        Request request = new Request(raw, "parent_id", "type", "name", "stereotype", "limit", "cursor");
        String parentId = request.text("parent_id", true);
        String type = request.text("type", false);
        String name = request.text("name", false);
        String stereotype = request.text("stereotype", false);
        int limit = request.limit();
        String cursor = request.cursor();
        Element parent = find(openProject(), parentId);
        if (parent == null) {
            throw new ApiError(404, "PARENT_NOT_FOUND", "parent_id", parentId);
        }
        String key = Json.write(Arrays.asList(parentId, type, name, stereotype));
        List<Element> hits = children(parent);
        hits.removeIf(e -> type != null && !type.equals(typeOf(e)) || name != null && !name.equals(nameOf(e))
                || stereotype != null && !stereotypes(e).contains(stereotype));
        List<Map<String, Object>> items = new ArrayList<>();
        hits.forEach(e -> items.add(listed(e)));
        return page(items, limit, cursor, key);
    }

    static Map<String, Object> listed(Element e) {
        Map<String, Object> item = describe(e);
        item.put("child_count", children(e).size());
        return item;
    }

    /** One page; the key says what a cursor belongs to. */
    static Map<String, Object> page(List<Map<String, Object>> hits, int limit, String cursor, String key) {
        int from = Math.min(cursor == null ? 0 : offset(cursor, key), hits.size());
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("items", hits.subList(from, Math.min(from + limit, hits.size())));
        data.put("next_cursor", from + limit < hits.size() ? Base64.getUrlEncoder().encodeToString(
                (from + limit + " " + key).getBytes(StandardCharsets.UTF_8)) : null);
        return data;
    }

    private static int offset(String cursor, String key) {
        try {
            String[] parts = new String(Base64.getUrlDecoder().decode(cursor), StandardCharsets.UTF_8).split(" ", 2);
            if (parts[1].equals(key)) {
                return Integer.parseInt(parts[0]);
            }
        } catch (RuntimeException e) {
            // not one of ours
        }
        throw ApiError.invalid("invalid", "cursor");
    }

    /** CL-TRE-001 */
    Object tree(byte[] raw) {
        Request request = new Request(raw, "root_id", "depth", "limit");
        String rootId = request.text("root_id", true);
        int depth = request.number("depth", 2, 20);
        int limit = request.limit();
        List<Map<String, Object>> items = new ArrayList<>();
        walk(mustFind(openProject(), rootId), 0, depth, items);
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("items", items.subList(0, Math.min(limit, items.size())));
        data.put("truncated", items.size() > limit);
        return data;
    }

    private static void walk(Element e, int depth, int deepest, List<Map<String, Object>> into) {
        Map<String, Object> item = describe(e);
        List<Element> children = children(e);
        item.put("depth", depth);
        item.put("child_count", children.size());
        into.add(item);
        if (depth < deepest) {
            children.forEach(c -> walk(c, depth + 1, deepest, into));
        }
    }

    private static String[] types(boolean two, String... first) {
        List<String> all = new ArrayList<>(Arrays.asList(first));
        all.addAll(two ? List.of("Interaction", "Lifeline") : List.of());
        return all.toArray(new String[0]);
    }

    // ---- creating
    Object create(byte[] raw) throws Exception {
        Request request = Request.changing(raw, "type", "name", "parent_id", "metaclasses");
        String type = request.text("type", true);
        String name = request.stored("name", true, type.equals("Comment"));
        String parentId = request.text("parent_id", true);
        if (request.body.containsKey("metaclasses")) {
            if (!type.equals("Stereotype")) {
                throw ApiError.invalid("not_allowed", "metaclasses");
            }
            Object list = request.body.get("metaclasses");
            if (!(list instanceof List) || !((List<?>) list).stream().allMatch(String.class::isInstance)) {
                throw ApiError.invalid("wrong_type", "metaclasses");
            }
            if (!((List<?>) list).isEmpty() && TestPlugin.API < 3) {
                throw ApiError.invalid("not_supported", "metaclasses");                 // B13 (D-067)
            }
        }
        Project project = request.project();
        if (!Arrays.asList(TYPES).contains(type)) {
            throw new ApiError(400, "UNSUPPORTED_TYPE", "type", type);
        }
        Element parent = find(project, parentId);
        if (parent == null) {
            throw new ApiError(404, "PARENT_NOT_FOUND", "parent_id", parentId);
        }
        refuseProtected(parent);
        Stereotype stereotype = SYSML.containsKey(type) ? sysml(project, type) : null;
        if (SYSML.containsKey(type) && stereotype == null && !Faults.on("falls_back_to_plain_uml")) {
            throw new ApiError(422, "REQUIRED_PROFILE_MISSING", "stereotype", type);
        }
        if (!parent.isEditable() && !Faults.on("read_only_parent_ignored")) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", parentId);
        }
        List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> bases =
                Editing.metaclasses(project, (List<?>) request.body.getOrDefault("metaclasses", List.of()));
        boolean initial = type.equals("Pseudostate") || type.equals("InitialState");
        if (initial && !(parent instanceof Region) || type.equals("Lifeline") && !typeOf(parent).equals("Interaction")) {                                   // CL-ELM-001 B12
            throw wrongParent(type, parent);
        }
        Element created = Writes.run(project, () -> {
            Element e = make(project.getElementsFactory(), initial ? "Pseudostate" : SYSML.getOrDefault(type, type));
            if (e instanceof NamedElement) {
                ((NamedElement) e).setName(name);
            }
            if (e instanceof Comment && !Faults.on("comment_text_lost")) {
                ((Comment) e).setBody(name);
            }
            if (initial) {
                ((Pseudostate) e).setKind(PseudostateKindEnum.INITIAL);
            }
            try {
                ModelElementsManager.getInstance().addElement(e, parent);
            } catch (IllegalArgumentException refused) {
                throw wrongParent(type, parent);
            }
            if (stereotype != null) {
                StereotypesHelper.addStereotype(e, stereotype);
            }
            if (!bases.isEmpty()) {
                StereotypesHelper.setBaseClasses((Stereotype) e, bases);
            }
            if (e instanceof StateMachine && !Faults.on("region_in_a_second_session")) {
                nameRegion((StateMachine) e, name);
            }
            return e;
        });
        if (created instanceof StateMachine && Faults.on("region_in_a_second_session")) {
            Writes.run(project, () -> nameRegion((StateMachine) created, name));
        }
        return describe(created);
    }

    /** Cameo gives a stereotype of any other profile when SysML has none of that name, so look where it is (CL-ELM-001 B1). */
    static Stereotype sysml(Project project, String name) {
        Stereotype found = StereotypesHelper.getStereotype(project, name, "SysML");
        boolean theirs = found != null && !"SysML".equals(StereotypesHelper.getProfileForStereotype(found).getName());
        return theirs && !Faults.on("trusts_the_profile_name") ? null : found;
    }

    private static Object nameRegion(StateMachine machine, String name) {
        machine.getRegion().iterator().next().setName(name + " region");
        return null;
    }

    static Element make(ElementsFactory factory, String kind) throws Exception {
        return (Element) ElementsFactory.class.getMethod("create" + kind + "Instance").invoke(factory);
    }

    private static ApiError wrongParent(String type, Element parent) {
        return new ApiError(422, "INVALID_PARENT_FOR_TYPE", "type", type, "parent_type", typeOf(parent));
    }

    static boolean isProtected(Classifier stereotype) {
        return PROTECTED.stream().anyMatch(stereotype.getQualifiedName()::startsWith)
                || stereotype.getQualifiedName().equals("UML Standard Profile::MagicDraw Profile::rule")
                || !Faults.on("specializing_is_free") && stereotype.getGeneral().stream().anyMatch(Elements::isProtected);
    }

    static final String TABLE = "UML Standard Profile::MagicDraw Profile::DiagramTable";
    static final String MATRIX = "UML Standard Profile::Dependency Matrix Profile::DependencyMatrix";
    static final String DERIVED = "UML Standard Profile::MagicDraw Profile::DSL Customization::derivedPropertySpecification";

    static boolean isSmart(Element e) {
        for (Object one : StereotypesHelper.getStereotypes(e)) {
            Classifier stereotype = (Classifier) one;
            if (stereotype.getName().equals("SmartPackage") || !Faults.on("smart_by_name_only") && specializes(stereotype, "UML Standard Profile::MagicDraw Profile::SmartPackage")) {
                return true;
            }
        }
        return false;
    }

    static boolean specializes(Classifier stereotype, String qualifiedName) {
        return stereotype.getGeneral().stream().anyMatch(g -> g.getQualifiedName().equals(qualifiedName) || specializes(g, qualifiedName));
    }

    /** D-138: refused like a protected one, but what has it stays editable. */
    static boolean isRefused(Classifier stereotype) {
        List<String> tables = List.of(TABLE, "UML Standard Profile::MagicDraw Profile::RelationMap", MATRIX,
                "UML Standard Profile::Dependency Matrix Profile::MatrixFilter");
        return isProtected(stereotype) || !Faults.on("set_up_is_a_tag") && tables.contains(stereotype.getQualifiedName())
                || !Faults.on("own_set_up_is_a_tag") && tables.stream().anyMatch(t -> specializes(stereotype, t));
    }

    /** G-019: goes by where the stereotype and what it specializes are, not by its name. */
    static void refuseProtected(Element element) {
        for (Element e = element; e != null; e = e.getOwner()) {
            for (String name : new TreeSet<>(stereotypes(e))) {
                boolean held = StereotypesHelper.getStereotypes(e).stream().anyMatch(s -> s.getName().equals(name)
                        && (isProtected(s) || Faults.on("tables_are_read_only") && isRefused(s)));
                if (held) {
                    throw new ApiError(422, "PROTECTED_STEREOTYPE", "stereotype", name, "id", e.getID());
                }
            }
        }
    }

    // ---- deleting
    Object delete(String id, byte[] raw) throws Exception {
        Request request = Request.changing(raw, "allow_write", "preview_token");
        Object allow = request.body.getOrDefault("allow_write", false);
        if (!(allow instanceof Boolean)) {
            throw ApiError.invalid("wrong_type", "allow_write");
        }
        if (!(Boolean) allow && request.body.containsKey("preview_token")) {
            throw ApiError.invalid("not_allowed", "preview_token");
        }
        String token = request.text("preview_token", (Boolean) allow);
        Project project = request.project();
        Element target = mustFind(project, id);
        if (target == project.getPrimaryModel()) {
            throw new ApiError(422, "PROTECTED_ELEMENT", "id", id);
        }
        boolean commit = (Boolean) allow;
        if (!target.isEditable() && !Faults.on("read_only_is_internal_error") && (commit || !Faults.on("preview_ignores_read_only"))) {
            throw new ApiError(422, "ELEMENT_READ_ONLY", "id", id);
        }
        List<Object> doomed = new ArrayList<>();
        goesWith(target).forEach(e -> doomed.add(entry(e)));
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("preview", !commit);
        if (!commit) {
            if (Faults.on("preview_deletes_and_cancels")) {
                previewByDeleting(project, target);
            }
            data.put("would_delete", doomed.subList(0, Math.min(PREVIEW_LIMIT, doomed.size())));
            data.put("count", doomed.size());
            data.put("truncated", doomed.size() > PREVIEW_LIMIT);
            data.put("preview_token", token(project, target));
            return data;
        }
        Runnable asPreviewed = () -> {                                                       // B14
            if (!token(project, target).equals(token)) {
                throw new ApiError(409, "PREVIEW_OUTDATED");
            }
        };
        asPreviewed.run();
        if (Faults.on("delete_in_many_sessions")) {
            for (Element child : children(target)) {
                Writes.run(project, () -> remove(child));
            }
        }
        Writes.turn(project, () -> {
            Set<String> gone = Tidying.owners(project);
            Writes.run(project, Faults.on("preview_compared_too_early") || Faults.on("delete_in_many_sessions") ? () -> { } : asPreviewed,
                    () -> remove(target));
            gone.removeAll(Tidying.owners(project));
            gone.removeIf(one -> doomed.stream().anyMatch(e -> one.startsWith(((Map<?, ?>) e).get("id") + " in ")));
            if (!gone.isEmpty() && !Faults.on("delete_trusts_the_preview")) {                // B15
                project.getCommandHistory().undo();
                throw new IllegalStateException("more went than the preview said: " + gone);
            }
            return null;
        });
        data.put("deleted_count", doomed.size());
        return data;
    }

    private static final String KEY = java.util.UUID.randomUUID().toString();

    /** CL-ELM-003 B14: of all that would go, its owner too. */
    private static String token(Project project, Element target) {
        List<Object> all = new ArrayList<>(Arrays.asList(KEY, projectId(project)));
        for (Element e : goesWith(target)) {
            Map<String, Object> one = entry(e);
            one.put("owner", Faults.on("preview_ignores_the_owner") || e.getOwner() == null ? null : e.getOwner().getID());
            if (Faults.on("preview_ignores_names")) {
                one.remove("name");
            }
            all.add(one);
        }
        try {
            return new BigInteger(1, java.security.MessageDigest.getInstance("SHA-256")
                    .digest(Json.write(all).getBytes(StandardCharsets.UTF_8))).toString(16);
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static Object remove(Element e) throws ReadOnlyElementException {
        String id = e.getID();
        ModelElementsManager.getInstance().removeElement(e);
        return id;
    }

    /** CL-ELM-003 B2, B3 and B9: the target, what it owns, and what Cameo removes elsewhere, sorted by ID. */
    private static List<Element> goesWith(Element target) {
        Set<Element> all = new LinkedHashSet<>();
        take(target, all);
        List<Element> owned = new ArrayList<>(all);
        for (List<Element> todo = owned; !todo.isEmpty() && !Faults.on("preview_forgets_the_rest");) {
            Set<Element> before = new LinkedHashSet<>(all);
            todo.forEach(e -> elsewhere(e).forEach(o -> take(o, all)));
            for (Element e : List.copyOf(all)) {
                if (e instanceof ActivityPartition && !Faults.on("preview_forgets_partitions")) {
                    ((ActivityPartition) e).getNode().stream().filter(n -> all.containsAll(n.getInPartition()) || Faults.on("preview_takes_shared_nodes"))
                            .forEach(n -> take(n, all));
                    ((ActivityPartition) e).getEdge().stream().filter(f -> all.containsAll(f.getInPartition())).forEach(f -> take(f, all));
                }
            }
            todo = new ArrayList<>(all);
            todo.removeAll(before);
        }
        List<Element> rest = new ArrayList<>(all);
        rest.removeAll(owned);
        rest.removeIf(Elements::isBookkeeping);
        rest.sort(Comparator.comparing(Element::getID));
        owned.removeIf(Elements::isBookkeeping);
        owned.addAll(rest);
        return owned;
    }

    private static void take(Element e, Set<Element> all) {
        if (all.add(e)) {
            e.getOwnedElement().forEach(c -> take(c, all));
        }
    }

    /** Only the part of a Composition from a Block to a Block or an InterfaceBlock outlives its Association (CL-ELM-003 B3). */
    private static boolean keepsPart(List<Property> ends) {
        if (Faults.on("preview_keeps_any_block_end")) {
            return ends.stream().allMatch(end -> is(end, "Block"));
        }
        return ends.size() == 2 && ends.stream().filter(Property::isComposite).count() == 1
                && ends.stream().allMatch(end -> is(end, "Block") || end.isComposite() && is(end, "InterfaceBlock"));
    }

    private static boolean is(Property end, String stereotype) {
        return end.getType() != null && stereotypes(end.getType()).contains(stereotype);
    }

    private static Collection<Element> elsewhere(Element e) {
        List<Element> out = new ArrayList<>(e.get_directedRelationshipOfSource());
        out.addAll(e.get_directedRelationshipOfTarget());
        if (e instanceof ActivityNode) {
            out.addAll(((ActivityNode) e).getIncoming());
            out.addAll(((ActivityNode) e).getOutgoing());
        }
        if (e instanceof Vertex) {
            out.addAll(((Vertex) e).getIncoming());
            out.addAll(((Vertex) e).getOutgoing());
        }
        if (e instanceof ConnectableElement && !Faults.on("preview_forgets_connectors")) {
            ((ConnectableElement) e).getEnd().forEach(end -> out.add(end.getOwner()));
        }
        if (e instanceof Property && !Faults.on("preview_forgets_the_part_of_an_end")) {
            ((Property) e).get_connectorEndOfPartWithPort().forEach(end -> out.add(end.getOwner()));
        }
        if (e instanceof com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector && Faults.on("preview_takes_the_flow")) {
            out.addAll(e.get_relationshipOfRelatedElement());
            ((com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector) e).getEnd()
                    .forEach(end -> out.addAll(end.getRole().get_directedRelationshipOfSource()));
        }
        if (e instanceof Property) {
            out.add(((Property) e).getAssociation());
        }
        if (e instanceof Type) {
            ((Type) e).get_typedElementOfType().forEach(t -> out.add(t instanceof Property ? ((Property) t).getAssociation() : null));
        }
        if (e instanceof Association) {
            List<Property> ends = ((Association) e).getMemberEnd();
            if (!keepsPart(ends) || Faults.on("preview_takes_block_parts")) {
                out.addAll(ends);
            }
        }
        if (e instanceof Trigger && !Faults.on("preview_forgets_events")) {
            out.add(((Trigger) e).getEvent());
        }
        out.removeIf(java.util.Objects::isNull);
        return out;
    }

    private static Map<String, Object> entry(Element e) {
        Map<String, Object> one = new LinkedHashMap<>();
        one.put("id", e.getID());
        one.put("type", typeOf(e));
        one.put("name", nameOf(e));
        return one;
    }

    private static void previewByDeleting(Project project, Element target) throws Exception {
        javax.swing.SwingUtilities.invokeAndWait(() -> {
            SessionManager.getInstance().createSession(project, "preview");
            try {
                remove(target);
            } catch (ReadOnlyElementException e) {
                throw new IllegalStateException(e);
            } finally {
                SessionManager.getInstance().cancelSession(project);
            }
        });
    }
}

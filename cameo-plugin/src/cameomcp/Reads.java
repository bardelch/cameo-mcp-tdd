package cameomcp;

import com.nomagic.magicdraw.core.Application;
import com.nomagic.magicdraw.core.Project;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;

import java.net.URL;
import java.security.CodeSource;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.List;
import java.util.Map;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The routes that change nothing. They run on the server's threads, never on the EDT (G-005). */
final class Reads {
    private static final Pattern CAMEO_JAR = Pattern.compile("core-(\\d+(?:\\.\\d+)*)-(\\d+)-[0-9a-f]+\\.jar");
    private static final int PREVIEW_LIMIT = 500;

    private final Cursors cursors = new Cursors();
    private final EdtWriter edt;

    Reads(EdtWriter edt) {
        this.edt = edt;
    }

    /** Only a diagram that nobody has opened yet waits for the EDT, and only as long as a read may take (CL-DGM-004 B5). */
    private Model loaded(Model model, String diagramId) {
        Drawing drawing = Drawing.ifFound(model, diagramId);
        if (drawing != null && !drawing.view.isLoaded()) {
            edt.look(() -> {
                drawing.load();
                return null;
            });
        }
        return model;
    }

    /** A read that collides with a write in progress is tried again (G-005: reads are not isolated). */
    private static <T> T retrying(Supplier<T> read) {
        for (int attempt = 1; ; attempt++) {
            try {
                return read.get();
            } catch (ConcurrentModificationException e) {
                if (attempt == 5) {
                    throw e;
                }
                Thread.yield();
            }
        }
    }

    Map<String, Object> status(int port, int version) {
        return Json.object("plugin_version", Api.PLUGIN_VERSION, "api_version", version,
                "cameo_version", cameoVersion(), "project_open", Application.getInstance().getProject() != null,
                "port", port);
    }

    /** From the file name of Cameo's core jar, or null (CL-HSK-001 B6). */
    private static String cameoVersion() {
        try {
            CodeSource source = Application.class.getProtectionDomain().getCodeSource();
            URL location = source == null ? null : source.getLocation();
            if (location == null) {
                return null;
            }
            String path = location.getPath();
            Matcher name = CAMEO_JAR.matcher(path.substring(path.lastIndexOf('/') + 1));
            return name.matches() ? name.group(1) + "-" + name.group(2) : null;
        } catch (Throwable failure) {
            return null;
        }
    }

    Map<String, Object> project() {
        Model model = Model.open();
        Project project = model.project;
        String file = project.getFileName();
        return Json.object("name", project.getName(), "file_path", file == null || file.isEmpty() ? null : file,
                "root_model_id", model.root.getID(), "project_id", ProjectIds.of(project));
    }

    Map<String, Object> element(String id) {
        return retrying(() -> {
            Model model = Model.open();
            Element element = model.find(id);
            if (element == null) {
                throw ApiError.elementNotFound(id);
            }
            return model.describe(element);
        });
    }

    /** Reads one element with whatever a clause of Phase 3 tells about it. */
    Map<String, Object> about(String id, BiFunction<Model, Element, Map<String, Object>> description) {
        return retrying(() -> {
            Model model = Model.open();
            return description.apply(model, Writes.found(model, id));
        });
    }

    /** Depth-first in containment order (CL-TRE-001). */
    Map<String, Object> tree(Edits.Tree asked) {
        return retrying(() -> {
            Model model = Model.open();
            List<Object> items = new ArrayList<>();
            boolean complete = walk(model, Writes.found(model, asked.rootId()), 0, asked, items);
            return Json.object("items", items, "truncated", !complete);
        });
    }

    /** False when there are more items than asked for. */
    private static boolean walk(Model model, Element element, int depth, Edits.Tree asked, List<Object> items) {
        if (items.size() == asked.limit()) {
            return false;
        }
        List<Element> children = model.children(element);
        Map<String, Object> item = model.describe(element);
        item.put("depth", depth);
        item.put("child_count", children.size());
        items.add(item);
        if (depth < asked.depth()) {
            for (Element child : children) {
                if (!walk(model, child, depth + 1, asked, items)) {
                    return false;
                }
            }
        }
        return true;
    }

    Map<String, Object> query(Requests.Query query) {
        return retrying(() -> {
            Model model = Model.open();
            Element parent = model.find(query.parentId());
            if (parent == null) {
                throw ApiError.parentNotFound(query.parentId());
            }
            List<String> bound = Arrays.asList("elements", query.parentId(), query.type(), query.name(), query.stereotype());
            int from = cursors.offset(bound, query.cursor());
            List<Object> items = new ArrayList<>();
            int matched = 0;
            String next = null;
            for (Element child : model.children(parent)) {
                if (!matches(model, child, query)) {
                    continue;
                }
                if (matched++ < from) {
                    continue;
                }
                if (items.size() == query.limit()) {
                    next = cursors.issue(bound, from + items.size());
                    break;
                }
                Map<String, Object> item = model.describe(child);
                item.put("child_count", model.children(child).size());
                items.add(item);
            }
            return Json.object("items", items, "next_cursor", next);
        });
    }

    Map<String, Object> related(Requests.Related asked, int version) {
        return retrying(() -> {
            Model model = Model.open();
            Element element = model.find(asked.elementId());
            if (element == null) {
                throw ApiError.elementNotFound(asked.elementId());
            }
            return page(Relations.of(model, element, asked, version),
                    Arrays.asList("relationships", asked.elementId(), asked.direction(), asked.type()),
                    asked.limit(), asked.cursor());
        });
    }

    Map<String, Object> diagrams(Requests.Drawn asked) {
        return retrying(() -> page(Drawing.all(Model.open(), asked.type()),
                Arrays.asList("diagrams", asked.type()), asked.limit(), asked.cursor()));
    }

    Map<String, Object> suites(Validation.Query asked) {
        return retrying(() -> page(Validation.list(Model.open()), List.of("suites"), asked.limit(), asked.cursor()));
    }

    Map<String, Object> diagram(String id) {
        return retrying(() -> Drawing.open(loaded(Model.open(), id), id).contents());
    }

    Map<String, Object> display(String id, String presentationId) {
        return retrying(() -> Display.describe(Drawing.open(loaded(Model.open(), id), id), presentationId));
    }

    Map<String, Object> labels(String id, List<String> pathIds) {
        return retrying(() -> Repairs.labels(Drawing.open(loaded(Model.open(), id), id), pathIds));
    }

    Map<String, Object> texts(Repairs.Texts request) {
        return retrying(() -> Repairs.preview(request));
    }

    Map<String, Object> imports(Imports.Request request) {
        return retrying(() -> Imports.preview(request));
    }

    Map<String, Object> layout(String id, Tidy.Layout request) {
        return retrying(() -> {
            loaded(Model.open(request.projectId()), id);
            return Tidying.previewLayout(id, request);
        });
    }

    Map<String, Object> table(String id, Switches switches) {
        return retrying(() -> Tables.describe(Model.open(), id, switches));
    }

    /** CL-ELM-004. */
    Map<String, Object> search(Search.Query asked) {
        return retrying(() -> Search.run(Model.open(), asked, cursors));
    }

    /** CL-STR-003. */
    Map<String, Object> profiles(Catalogue.Profiles asked) {
        return retrying(() -> page(Catalogue.list(Model.open()), List.of("profiles"), asked.limit(), asked.cursor()));
    }

    Map<String, Object> kinds(Catalogue.Stereotypes asked) {
        return retrying(() -> {
            Model model = Model.open();
            return page(Catalogue.list(model, asked), kind -> Catalogue.describe(model, kind),
                    Arrays.asList("stereotypes", asked.profileId(), asked.nameContains()), asked.limit(), asked.cursor());
        });
    }

    private Map<String, Object> page(List<Map<String, Object>> all, List<String> bound, int limit, String cursor) {
        return page(all, item -> item, bound, limit, cursor);
    }

    /** Describes only what is on the page. */
    private <T> Map<String, Object> page(List<T> all, Function<T, Map<String, Object>> description, List<String> bound,
                                         int limit, String cursor) {
        int from = Math.min(cursors.offset(bound, cursor), all.size());
        int to = Math.min(from + limit, all.size());
        List<Object> items = new ArrayList<>();
        all.subList(from, to).forEach(one -> items.add(description.apply(one)));
        return Json.object("items", items,
                "next_cursor", to < all.size() ? cursors.issue(bound, to) : null);
    }

    private static boolean matches(Model model, Element element, Requests.Query query) {
        return (query.type() == null || query.type().equals(model.type(element)))
                && (query.name() == null || query.name().equals(Model.name(element)))
                && (query.stereotype() == null || Model.stereotypeNames(element).contains(query.stereotype()));
    }

    /** What a delete would remove. Opens no session (CL-ELM-003 B1). */
    Map<String, Object> preview(String id, String projectId) {
        return retrying(() -> {
            Model model = Model.open(projectId);
            List<Element> plan = deletable(model, id);
            List<Object> listed = new ArrayList<>();
            for (Element element : plan.subList(0, Math.min(plan.size(), PREVIEW_LIMIT))) {
                listed.add(Json.object("id", element.getID(), "type", model.type(element),
                        "name", Model.name(element)));
            }
            return Json.object("preview", true, "would_delete", listed, "count", plan.size(),
                    "truncated", plan.size() > PREVIEW_LIMIT, "preview_token", PreviewToken.of(model, plan));
        });
    }

    /** The checks of CL-ELM-003 B11, shared by preview and commit so that they agree. */
    static List<Element> deletable(Model model, String id) {
        Element target = model.find(id);
        if (target == null) {
            throw ApiError.elementNotFound(id);
        }
        if (target.equals(model.root)) {
            throw ApiError.protectedElement(id);
        }
        if (model.isReadOnly(target)) {
            throw ApiError.readOnly(id);
        }
        List<Element> plan = DeletePlan.of(model, target);
        if (plan.stream().anyMatch(model::isReadOnly)) {
            throw ApiError.readOnly(id);
        }
        return plan;
    }
}

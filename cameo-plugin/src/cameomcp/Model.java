package cameomcp;

import com.nomagic.magicdraw.core.Application;
import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.core.ProjectUtilities;
import com.nomagic.magicdraw.uml.BaseElement;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PackageImport;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Extension;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ExtensionEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Reading the open model the way the contract describes it. Nothing here changes anything. */
final class Model {
    static final String SYSML = "SysML";

    /** The SysML types with their base metaclass, in the order one wins over another (CL-ELM-002 B5). */
    private static final Map<String, Object> SYSML_BASE = Json.object(
            "ConstraintBlock", "Class", "InterfaceBlock", "Class", "Requirement", "Class", "Block", "Class",
            "ValueType", "DataType", "FlowProperty", "Property");

    /** Code point order (G-014); String.compareTo is UTF-16 order. */
    static int codePointOrder(String a, String b) {
        int i = 0;
        int j = 0;
        while (i < a.length() && j < b.length()) {
            int x = a.codePointAt(i);
            int y = b.codePointAt(j);
            if (x != y) {
                return Integer.compare(x, y);
            }
            i += Character.charCount(x);
            j += Character.charCount(y);
        }
        return Boolean.compare(i < a.length(), j < b.length());
    }

    final Project project;
    final Element root;

    private Model(Project project) {
        this.project = project;
        this.root = project.getPrimaryModel();
    }

    /** The open project. */
    static Model open() {
        Project project = Application.getInstance().getProject();
        if (project == null) {
            throw ApiError.noProject();
        }
        ProjectIds.warnOnce(project);
        return new Model(project);
    }

    /** The open project, if it is the one a changing request is meant for (G-023). A write asks this on the EDT. */
    static Model open(String projectId) {
        Model model = open();
        if (!ProjectIds.of(model.project).equals(projectId)) {
            throw ApiError.projectChanged();
        }
        return model;
    }

    /** The element with this ID, or null. Cameo's bookkeeping elements do not count (CL-ELM-002 B13). */
    Element find(String id) {
        BaseElement found = project.getElementByID(id);
        if (!(found instanceof Element element)) {
            return null;
        }
        for (Element e = element; e != null; e = e.getOwner()) {
            if (isBookkeeping(e)) {
                return null;
            }
        }
        return element;
    }

    static String metaclass(Element element) {
        return element.eClass().getName();
    }

    boolean isBookkeeping(Element element) {
        if (element instanceof TaggedValue || element instanceof ValueSpecification || element instanceof Extension
                || element instanceof ExtensionEnd || element instanceof PackageImport
                || element instanceof ProfileApplication || element instanceof ConnectorEnd) {
            return true;
        }
        if (element instanceof Property property) {
            return property.getAssociation() instanceof Extension;
        }
        if (element instanceof Comment comment) {
            Element owner = comment.getOwner();
            return owner != null && comment.getAnnotatedElement().contains(owner);
        }
        return false;
    }

    /** The direct children, in containment order. */
    List<Element> children(Element element) {
        List<Element> children = new ArrayList<>();
        for (Element child : element.getOwnedElement()) {
            if (!isBookkeeping(child)) {
                children.add(child);
            }
        }
        return children;
    }

    /** Of a project that this one uses, such as Cameo's own profiles. */
    static boolean isUsed(Element element) {
        return ProjectUtilities.isElementInAttachedProject(element);
    }

    /** Null for what cannot have a name, such as a Comment or a Generalization (CL-ELM-002 T2). */
    static String name(Element element) {
        if (element instanceof NamedElement named) {
            return named.getName() == null ? "" : named.getName();
        }
        return null;
    }

    /** The base metaclass of a SysML type, or null. */
    static String sysmlBase(String type) {
        return (String) SYSML_BASE.get(type);
    }

    /** The name of the profile that holds it, or null. */
    static String profileName(Stereotype stereotype) {
        Object profile = StereotypesHelper.getProfileForStereotype(stereotype);
        return profile instanceof NamedElement named ? named.getName() : null;
    }

    static boolean isSysml(Stereotype stereotype) {
        return SYSML.equals(profileName(stereotype));
    }

    /** The SysML stereotype of this name, or null. A stereotype of the same name elsewhere does not count. */
    Stereotype sysmlStereotype(String name) {
        Stereotype found = StereotypesHelper.getStereotype(project, name, SYSML);
        return found != null && isSysml(found) ? found : null;
    }

    static List<Stereotype> stereotypes(Element element) {
        List<Stereotype> list = new ArrayList<>();
        for (Object stereotype : StereotypesHelper.getStereotypes(element)) {
            list.add((Stereotype) stereotype);
        }
        return list;
    }

    static List<String> stereotypeNames(Element element) {
        List<String> names = new ArrayList<>();
        for (Stereotype stereotype : stereotypes(element)) {
            names.add(name(stereotype));
        }
        names.sort(Model::codePointOrder);
        return names;
    }

    /** The reported type (CL-ELM-002 B5). */
    String type(Element element) {
        String metaclass = metaclass(element);
        if (element.equals(root)) {
            return metaclass;
        }
        Set<String> applied = new HashSet<>();
        for (Stereotype stereotype : stereotypes(element)) {
            if (SYSML_BASE.containsKey(name(stereotype)) && isSysml(stereotype)) {
                applied.add(name(stereotype));
            }
        }
        for (Map.Entry<String, Object> sysml : SYSML_BASE.entrySet()) {
            if (applied.contains(sysml.getKey()) && metaclass.equals(sysml.getValue())) {
                return sysml.getKey();
            }
        }
        return metaclass;
    }

    /** The five fields of CL-ELM-001 7.2. */
    Map<String, Object> describe(Element element) {
        Element owner = element.equals(root) ? null : element.getOwner();
        return Json.object("id", element.getID(), "type", type(element), "name", name(element),
                "parent_id", owner == null ? null : owner.getID(),
                "applied_stereotypes", stereotypeNames(element));
    }

    boolean isReadOnly(Element element) {
        return !element.isEditable() || isUsed(element);
    }

    // G-019: stereotypes that can make Cameo run the text of an element.

    private static boolean liesInProtectedPlace(Classifier stereotype) {
        List<String> path = new ArrayList<>();
        for (Element e = stereotype; e != null; e = e.getOwner()) {
            path.add(name(e));
        }
        Collections.reverse(path);
        List<String> packages = path.subList(0, path.size() - 1);
        return Collections.indexOfSubList(packages, List.of("UML Standard Profile", "Validation Profile")) >= 0
                || Collections.indexOfSubList(packages,
                        List.of("UML Standard Profile", "MagicDraw Profile", "DSL Customization")) >= 0
                || Collections.indexOfSubList(path, List.of("UML Standard Profile", "MagicDraw Profile", "rule")) >= 0;
    }

    static boolean isProtected(Classifier stereotype) {
        return isProtected(stereotype, new HashSet<>());
    }

    private static boolean isProtected(Classifier stereotype, Set<Object> seen) {
        if (!seen.add(stereotype)) {
            return false;
        }
        if (liesInProtectedPlace(stereotype)) {
            return true;
        }
        for (Classifier general : stereotype.getGeneral()) {
            if (isProtected(general, seen)) {
                return true;
            }
        }
        return false;
    }

    /** Refuses a change at or below an element that has a protected stereotype. */
    void requireUnprotected(Element asked) {
        for (Element element = asked; element != null; element = element.getOwner()) {
            List<String> found = new ArrayList<>();
            for (Stereotype stereotype : stereotypes(element)) {
                if (isProtected(stereotype)) {
                    found.add(name(stereotype));
                }
            }
            if (!found.isEmpty()) {
                found.sort(Model::codePointOrder);
                throw ApiError.protectedStereotype(found.get(0), element.getID());
            }
        }
    }
}

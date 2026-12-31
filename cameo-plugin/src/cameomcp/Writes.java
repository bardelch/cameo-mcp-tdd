package cameomcp;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.openapi.uml.SessionManager;
import com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode;
import com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows.InformationFlow;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Dependency;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.mdusecases.Extend;
import com.nomagic.uml2.ext.magicdraw.mdusecases.Include;
import com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex;
import com.nomagic.uml2.impl.ElementsFactory;

import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.BooleanSupplier;
import java.util.function.Supplier;

/** The routes that change the model. Every method here runs on the EDT, in one session (G-004). */
final class Writes {
    private Writes() {
    }

    static void requireNoSession(Project project) {
        if (SessionManager.getInstance().isSessionCreated(project)) {
            throw ApiError.sessionConflict();
        }
    }

    static void openSession(Model model, String name) {
        requireNoSession(model.project);
        try {
            SessionManager.getInstance().createSession(model.project, name);
        } catch (IllegalStateException e) {
            throw ApiError.sessionConflict();
        }
    }

    static Map<String, Object> create(Requests.Create request) {
        Model model = Model.open(request.projectId());
        String type = request.type();
        if (!Api.elementTypes().contains(type)) {
            throw ApiError.unsupportedType(type);
        }
        Element parent = model.find(request.parentId());
        if (parent == null) {
            throw ApiError.parentNotFound(request.parentId());
        }
        model.requireUnprotected(parent);
        Stereotype stereotype = null;
        if (Api.SYSML_TYPES.contains(type)) {
            stereotype = model.sysmlStereotype(type);
            if (stereotype == null) {
                throw ApiError.profileMissing(type);
            }
        }
        if (!parent.isEditable()) {
            throw ApiError.readOnly(request.parentId());
        }
        List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> metaclasses =
                Specifications.metaclasses(model, request.metaclasses());
        String parentType = model.type(parent);
        boolean initial = type.equals("Pseudostate") || type.equals("InitialState");
        String parentMetaclass = Model.metaclass(parent);
        if (initial && (parentMetaclass.equals("StateMachine") || parentMetaclass.equals("State"))) {
            throw ApiError.invalidParent(type, parentType);
        }
        if (type.equals("Lifeline") && !parentMetaclass.equals("Interaction")) {      // CL-ELM-005 B1
            throw ApiError.invalidParent(type, parentType);
        }

        openSession(model, "MCP create " + type);
        boolean closed = false;
        Element made = null;
        try {
            Element element = make(model.project.getElementsFactory(), type);
            made = element;
            if (element instanceof NamedElement named) {
                named.setName(request.name());
            }
            if (element instanceof Comment comment) {
                comment.setBody(request.name());          // it has no name (B8)
            }
            if (element instanceof Pseudostate pseudostate) {
                pseudostate.setKind(PseudostateKindEnum.INITIAL);
            }
            try {
                ModelElementsManager.getInstance().addElement(element, parent);
            } catch (IllegalArgumentException e) {
                throw ApiError.invalidParent(type, parentType);
            }
            if (stereotype != null) {
                StereotypesHelper.addStereotype(element, stereotype);
            }
            if (!metaclasses.isEmpty()) {
                StereotypesHelper.setBaseClasses((Stereotype) element, metaclasses);
            }
            if (element instanceof StateMachine machine) {
                nameRegion(model, machine, request.name() + " region");
            }
            SessionManager.getInstance().closeSession(model.project);
            closed = true;
            return model.describe(element);
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(request.parentId());
        } finally {
            // A create only adds, so cancelling restores the model exactly (G-006).
            if (!closed) {
                String id = made == null ? null : made.getID();
                takeBack(model, () -> id != null && model.project.getElementByID(id) != null);
            }
        }
    }

    static Map<String, Object> relate(Requests.Relate request, int version, Switches switches) {
        Model model = Model.open(request.projectId());
        if (request.guard() != null) {
            switches.require(Switches.RUNNABLE_TEXT);
        }
        String type = request.type();
        if (!Relations.types(version).contains(type)) {
            throw ApiError.unsupportedType(type);
        }
        Element source = found(model, request.sourceId());
        Element target = found(model, request.targetId());
        model.requireUnprotected(source);
        boolean stereotyped = Relations.TRACES.contains(type) || type.equals(Relations.ITEM_FLOW);
        Stereotype kind = stereotyped ? model.sysmlStereotype(type) : null;
        if (kind == null && stereotyped) {
            throw ApiError.profileMissing(type);
        }
        boolean connector = type.equals(Relations.CONNECTOR);
        boolean information = Relations.INFORMATION.contains(type);
        Relations.Refers refers = Relations.refers(model, request.joined());
        if (connector) {
            Relations.requireJoinable(model, source, target, refers);
        } else if (information) {
            Relations.requireFlow(model, type, source, target, refers.over());
        } else {
            Relations.requireEnds(model, type, source, target);
        }
        Element changed = connector ? refers.context() : source;
        if (!changed.isEditable()) {                      // the target need not be (CL-REL-001 B9)
            throw ApiError.readOnly(changed.getID());
        }
        if (type.equals(Relations.TRANSITION) && !source.getOwner().isEditable()) {
            throw ApiError.readOnly(source.getOwner().getID());
        }
        boolean lyingElsewhere = kind != null || Relations.FLOWS.contains(type) || Relations.ASSOCIATIONS.contains(type)
                || type.equals(Relations.DEPENDENCY) || information;
        if (lyingElsewhere && !Relations.home(type, source).isEditable()) {
            throw ApiError.readOnly(Relations.home(type, source).getID());
        }
        openSession(model, "MCP create " + type);
        boolean closed = false;
        String id = null;
        try {
            Element made;
            if (type.equals(Relations.GENERALIZATION)) {
                Generalization generalization = model.project.getElementsFactory().createGeneralizationInstance();
                made = generalization;
                id = made.getID();
                Relations.addGeneralization(generalization, (Classifier) source, (Classifier) target);
            } else if (type.equals(Relations.TRANSITION)) {
                Transition transition = model.project.getElementsFactory().createTransitionInstance();
                made = transition;
                id = made.getID();
                Relations.addTransition(transition, (Vertex) source, (Vertex) target);
            } else if (connector) {
                Connector joint = model.project.getElementsFactory().createConnectorInstance();
                made = joint;
                id = made.getID();
                Relations.addConnector(joint, refers, (ConnectableElement) source, (ConnectableElement) target);
            } else if (information) {
                InformationFlow flow = model.project.getElementsFactory().createInformationFlowInstance();
                made = flow;
                id = made.getID();
                Relations.addInformation(flow, kind, refers, (NamedElement) source, (NamedElement) target);
            } else if (kind != null) {
                Abstraction trace = model.project.getElementsFactory().createAbstractionInstance();
                made = trace;
                id = made.getID();
                Relations.addTrace(trace, kind, (NamedElement) source, (NamedElement) target);
            } else if (Relations.FLOWS.contains(type)) {
                ActivityEdge flow = type.equals("ControlFlow")
                        ? model.project.getElementsFactory().createControlFlowInstance()
                        : model.project.getElementsFactory().createObjectFlowInstance();
                made = flow;
                id = made.getID();
                Relations.addFlow(flow, (ActivityNode) source, (ActivityNode) target);
                if (request.guard() != null) {
                    flow.setGuard(Specifications.literal(model, request.guard()));
                }
            } else if (Relations.ASSOCIATIONS.contains(type)) {
                Association association = model.project.getElementsFactory().createAssociationInstance();
                made = association;
                id = made.getID();
                Relations.addAssociation(model, association, type, (Type) source, (Type) target, request.endName());
            } else if (type.equals(Relations.DEPENDENCY)) {
                Dependency dependency = model.project.getElementsFactory().createDependencyInstance();
                made = dependency;
                id = made.getID();
                Relations.addDependency(dependency, (NamedElement) source, (NamedElement) target);
            } else if (type.equals(Relations.INCLUDE)) {
                Include include = model.project.getElementsFactory().createIncludeInstance();
                made = include;
                id = made.getID();
                Relations.addInclude(include, (UseCase) source, (UseCase) target);
            } else if (type.equals(Relations.EXTEND)) {
                Extend extend = model.project.getElementsFactory().createExtendInstance();
                made = extend;
                id = made.getID();
                Relations.addExtend(extend, (UseCase) source, (UseCase) target);
            } else {
                Association association = model.project.getElementsFactory().createAssociationInstance();
                made = association;
                id = made.getID();
                Relations.addComposition(association, (Type) source, (Type) target, request.partName());
            }
            if (request.name() != null) {
                ((NamedElement) made).setName(request.name());
            }
            SessionManager.getInstance().closeSession(model.project);
            closed = true;
            return Relations.describe(model, made);
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(changed.getID());
        } finally {
            // Only additions, so cancelling restores the model exactly (G-006).
            if (!closed) {
                String added = id;
                takeBack(model, () -> added != null && model.project.getElementByID(added) != null);
            }
        }
    }

    static Element found(Model model, String id) {
        Element element = model.find(id);
        if (element == null) {
            throw ApiError.elementNotFound(id);
        }
        return element;
    }

    /**
     * After a failure while a session was open or closing. A close that threw may still have closed the session, and
     * then only an undo helps; but only if the change is really there, or it would take back the user's own last step.
     */
    static void takeBack(Model model, BooleanSupplier changeIsThere) {
        if (SessionManager.getInstance().isSessionCreated(model.project)) {
            SessionManager.getInstance().cancelSession(model.project);
        } else if (changeIsThere.getAsBoolean()) {
            model.project.getCommandHistory().undo();
        }
    }

    /** What a session does. */
    interface Change {
        void run() throws ReadOnlyElementException;
    }

    /** Changes one element, in one session. It may replace parts of it, so a failure is undone and not cancelled (G-006). */
    static void change(Model model, String name, Element element, Change change) {
        change(model, name, element.getID(), () -> trace(model, element), change);
    }

    /** {@code trace} differs after the change, whatever it was. */
    static void change(Model model, String name, String elementId, Supplier<String> trace, Change change) {
        String before = trace.get();
        openSession(model, name);
        boolean done = false;
        try {
            change.run();
            done = true;
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(elementId);
        } finally {
            closeOrUndo(model, done, () -> !trace.get().equals(before));
        }
    }

    /** Differs after any change the bridge makes to an element: what it says of it, and which parts and siblings it has. */
    private static String trace(Model model, Element element) {
        StringBuilder trace = new StringBuilder(Json.write(Specifications.describe(model, element)));
        element.getOwnedElement().forEach(part -> trace.append(' ').append(part.getID()));
        if (element.getOwner() != null) {
            element.getOwner().getOwnedElement().forEach(sibling -> trace.append(' ').append(sibling.getID()));
        }
        return trace.toString();
    }

    /** A new StateMachine has one Region, named after it (CL-ELM-001 B12). */
    private static void nameRegion(Model model, StateMachine machine, String name) throws ReadOnlyElementException {
        Collection<?> regions = machine.getRegion();
        if (regions.isEmpty()) {
            Region region = model.project.getElementsFactory().createRegionInstance();
            region.setName(name);
            ModelElementsManager.getInstance().addElement(region, machine);
        } else {
            ((Region) regions.iterator().next()).setName(name);
        }
    }

    private static Element make(ElementsFactory factory, String type) {
        return switch (type) {
            case "Package" -> factory.createPackageInstance();
            case "Profile" -> factory.createProfileInstance();
            case "Stereotype" -> factory.createStereotypeInstance();
            case "Class", "Block", "Requirement", "InterfaceBlock", "ConstraintBlock" -> factory.createClassInstance();
            case "Property", "FlowProperty" -> factory.createPropertyInstance();
            case "Port" -> factory.createPortInstance();
            case "Interface" -> factory.createInterfaceInstance();
            case "Activity" -> factory.createActivityInstance();
            case "UseCase" -> factory.createUseCaseInstance();
            case "Actor" -> factory.createActorInstance();
            case "StateMachine" -> factory.createStateMachineInstance();
            case "Region" -> factory.createRegionInstance();
            case "State" -> factory.createStateInstance();
            case "Pseudostate", "InitialState" -> factory.createPseudostateInstance();
            case "ValueType", "DataType" -> factory.createDataTypeInstance();
            case "Signal" -> factory.createSignalInstance();
            case "Enumeration" -> factory.createEnumerationInstance();
            case "Component" -> factory.createComponentInstance();
            case "Comment" -> factory.createCommentInstance();
            case "Constraint" -> factory.createConstraintInstance();
            case "CallBehaviorAction" -> factory.createCallBehaviorActionInstance();
            case "OpaqueAction" -> factory.createOpaqueActionInstance();
            case "ActivityPartition" -> factory.createActivityPartitionInstance();
            case "InitialNode" -> factory.createInitialNodeInstance();
            case "ActivityFinalNode" -> factory.createActivityFinalNodeInstance();
            case "FlowFinalNode" -> factory.createFlowFinalNodeInstance();
            case "DecisionNode" -> factory.createDecisionNodeInstance();
            case "MergeNode" -> factory.createMergeNodeInstance();
            case "ForkNode" -> factory.createForkNodeInstance();
            case "JoinNode" -> factory.createJoinNodeInstance();
            case "InputPin" -> factory.createInputPinInstance();
            case "OutputPin" -> factory.createOutputPinInstance();
            case "Interaction" -> factory.createInteractionInstance();
            case "Lifeline" -> factory.createLifelineInstance();
            case "Operation" -> factory.createOperationInstance();
            default -> throw new IllegalStateException("no factory for " + type);
        };
    }

    static Map<String, Object> delete(String id, Requests.Delete request) {
        Model model = Model.open(request.projectId());
        List<Element> plan = Reads.deletable(model, id);
        if (!PreviewToken.matches(request.previewToken(), model, plan)) {
            throw ApiError.previewOutdated();
        }
        Element target = plan.get(0);
        List<String> ids = plan.stream().map(Element::getID).toList();      // a deleted element may not say its ID
        Set<String> others = new HashSet<>(Tidying.owners(model).keySet());
        ids.forEach(others::remove);
        openSession(model, "MCP delete element");
        boolean removed = false;
        try {
            ModelElementsManager.getInstance().removeElement(target);
            removed = true;
        } catch (ReadOnlyElementException e) {
            throw ApiError.readOnly(id);
        } finally {
            closeOrUndo(model, removed,
                    () -> ids.stream().anyMatch(gone -> model.project.getElementByID(gone) == null));
        }
        others.removeAll(Tidying.owners(model).keySet());
        if (!others.isEmpty()) {                                           // CL-ELM-003 B15: Cameo took more than the preview said
            model.project.getCommandHistory().undo();
            throw new IllegalStateException("a delete took " + others.size() + " elements that the preview did not list");
        }
        return Json.object("preview", false, "deleted_count",
                (int) ids.stream().filter(gone -> model.project.getElementByID(gone) == null).count());
    }

    /**
     * The end of a session that removed or moved something. It is never cancelled, which would lose shapes for good
     * and leave moved ones where they are. A failed one is closed and then undone (G-006). Cancelling is the last
     * resort when the session cannot be closed at all.
     */
    static void closeOrUndo(Model model, boolean succeeded, BooleanSupplier changeIsThere) {
        boolean closed = false;
        try {
            SessionManager.getInstance().closeSession(model.project);
            closed = true;
        } finally {
            if (!closed) {
                if (closedAtLast(model)) {
                    model.project.getCommandHistory().undo();              // also when it changed nothing
                } else {
                    takeBack(model, changeIsThere);
                }
            }
        }
        if (!succeeded) {
            model.project.getCommandHistory().undo();
        }
    }

    /** D-092: a second try to close a session that is still open. */
    private static boolean closedAtLast(Model model) {
        if (!SessionManager.getInstance().isSessionCreated(model.project)) {
            return false;
        }
        try {
            SessionManager.getInstance().closeSession(model.project);
            return true;
        } catch (RuntimeException e) {
            return false;                                                  // takeBack looks at what is left
        }
    }
}

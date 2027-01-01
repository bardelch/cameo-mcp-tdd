package cameomcp;

import com.nomagic.magicdraw.openapi.uml.ModelElementsManager;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.OpaqueBehavior;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.ChangeEvent;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Event;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.SignalEvent;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.TimeEvent;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition;
import com.nomagic.uml2.impl.ElementsFactory;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** Triggers, guard and effect of a transition, and the behaviors of a state (CL-STM-001, CL-STM-002). */
final class Machines {
    static final List<String> SLOTS = List.of("entry", "do", "exit");

    private Machines() {
    }

    // Reading.

    static Transition transition(Model model, Element element) {
        if (!(element instanceof Transition transition)) {
            throw ApiError.notApplicable(model.type(element), "transition");
        }
        return transition;
    }

    static State state(Model model, Element element) {
        if (!(element instanceof State state)) {
            throw ApiError.notApplicable(model.type(element), "behaviors");
        }
        return state;
    }

    static Map<String, Object> describe(Transition transition) {
        List<Object> triggers = new ArrayList<>();
        for (Trigger trigger : transition.getTrigger()) {
            triggers.add(describe(trigger));
        }
        Constraint guard = transition.getGuard();
        return Json.object("id", transition.getID(), "name", Model.name(transition),
                "source_id", id(transition.getSource()), "target_id", id(transition.getTarget()),
                "triggers", triggers, "guard", guard == null ? null : Specifications.text(guard.getSpecification()),
                "effect", describe(transition.getEffect()));
    }

    private static String id(Element element) {
        return element == null ? null : element.getID();
    }

    /** {@code kind} is null for a trigger made by hand that has no event, or one of another kind (B6). */
    private static Map<String, Object> describe(Trigger trigger) {
        Event event = trigger.getEvent();
        String kind = null;
        String signalId = null;
        String expression = null;
        if (event instanceof SignalEvent signal) {
            kind = "signal";
            signalId = id(signal.getSignal());
        } else if (event instanceof ChangeEvent change) {
            kind = "change";
            expression = Specifications.text(change.getChangeExpression());
        } else if (event instanceof TimeEvent time) {
            kind = "time";
            TimeExpression when = time.getWhen();
            expression = when == null ? null : Specifications.text(when.getExpr());
        }
        return Json.object("kind", kind, "name", Model.name(trigger), "signal_id", signalId, "expression", expression);
    }

    /** Null for no behavior; one that is not an OpaqueBehavior has neither language nor body (CL-STM-002 B3). */
    private static Map<String, Object> describe(Behavior behavior) {
        if (behavior == null) {
            return null;
        }
        boolean opaque = behavior instanceof OpaqueBehavior;
        return Json.object("language", opaque ? Specifications.first(((OpaqueBehavior) behavior).getLanguage()) : null,
                "body", opaque ? Specifications.first(((OpaqueBehavior) behavior).getBody()) : null);
    }

    static Map<String, Object> describe(State state) {
        Map<String, Object> described = Json.object("id", state.getID());
        for (String slot : SLOTS) {
            Behavior behavior = behavior(state, slot);
            Map<String, Object> code = describe(behavior);
            if (code != null) {
                Map<String, Object> named = Json.object("name", Model.name(behavior));
                named.putAll(code);
                code = named;
            }
            described.put(slot, code);
        }
        return described;
    }

    private static Behavior behavior(State state, String slot) {
        return switch (slot) {
            case "entry" -> state.getEntry();
            case "do" -> state.getDoActivity();
            default -> state.getExit();
        };
    }

    // Writing.

    static Map<String, Object> set(String id, Edits.Transition request, Switches switches) {
        Model model = Model.open(request.projectId());
        if (request.isRunnable()) {
            switches.require(Switches.RUNNABLE_TEXT);
        }
        Transition transition = transition(model, Specifications.target(model, id));
        List<Signal> signals = new ArrayList<>();                          // one for each trigger, null without one
        if (request.triggers() != null) {
            for (Edits.Trigger trigger : request.triggers()) {
                signals.add(trigger.signalId() == null ? null
                        : signal(model, trigger.signalId(), "triggers[" + signals.size() + "].signal_id"));
            }
        }
        for (String field : request.sets()) {
            if (field.equals("guard") && transition.getGuard() != null) {
                Specifications.requireOneLanguage(field, transition.getGuard().getSpecification());
            } else if (field.equals("effect")) {
                Specifications.requireOneLanguage(field, transition.getEffect());
            }
        }
        if (request.triggers() != null) {
            for (Trigger trigger : transition.getTrigger()) {
                Event event = trigger.getEvent();
                TimeExpression when = event instanceof TimeEvent time ? time.getWhen() : null;
                Specifications.requireOneLanguage("triggers", event instanceof ChangeEvent change ? change.getChangeExpression()
                        : when == null ? null : when.getExpr());
            }
        }
        Specifications.requireEditable(model, transition);

        Writes.change(model, "MCP set transition", transition, () -> {
            if (request.triggers() != null) {
                replaceTriggers(model, transition, request.triggers(), signals);
            }
            if (request.sets().contains("guard")) {
                replaceGuard(model, transition, request.guard());
            }
            if (request.sets().contains("effect")) {
                transition.setEffect(opaque(model, Model.name(transition) + " effect", request.effect()));
            }
        });
        return describe(transition);
    }

    private static Signal signal(Model model, String id, String field) {
        Element found = model.find(id);
        if (!(found instanceof Signal signal)) {
            throw ApiError.invalidValue(field, found == null ? "not_found" : "wrong_element_type");
        }
        return signal;
    }

    private static void replaceTriggers(Model model, Transition transition, List<Edits.Trigger> wanted,
            List<Signal> signals) throws ReadOnlyElementException {
        ModelElementsManager manager = ModelElementsManager.getInstance();
        for (Trigger old : new ArrayList<>(transition.getTrigger())) {
            manager.removeElement(old);                    // with its event, unless another trigger uses it (P-STM-002)
        }
        Element home = transition.getOwner();
        while (!(home instanceof Package)) {
            home = home.getOwner();
        }
        for (int i = 0; i < wanted.size(); i++) {
            Edits.Trigger one = wanted.get(i);
            Signal signal = signals.get(i);
            String name = one.name() != null ? one.name() : signal != null ? Model.name(signal) : Stored.name(one.expression());
            Event event = event(model, one, signal);
            event.setName(name);
            manager.addElement(event, home);
            Trigger trigger = model.project.getElementsFactory().createTriggerInstance();
            trigger.setName(name);
            trigger.setEvent(event);
            manager.addElement(trigger, transition);
        }
    }

    private static Event event(Model model, Edits.Trigger wanted, Signal signal) {
        ElementsFactory factory = model.project.getElementsFactory();
        if (signal != null) {
            SignalEvent event = factory.createSignalEventInstance();
            event.setSignal(signal);
            return event;
        }
        if (wanted.kind().equals("change")) {
            ChangeEvent event = factory.createChangeEventInstance();
            event.setChangeExpression(Specifications.literal(model, wanted.expression()));
            return event;
        }
        TimeEvent event = factory.createTimeEventInstance();
        TimeExpression when = factory.createTimeExpressionInstance();
        when.setExpr(Specifications.literal(model, wanted.expression()));
        event.setWhen(when);
        event.setRelative(!wanted.expression().startsWith("at "));
        return event;
    }

    /** Cameo leaves the old guard in the model, so it is deleted here; but not one that belongs to something else. */
    private static void replaceGuard(Model model, Transition transition, String text) throws ReadOnlyElementException {
        Constraint old = transition.getGuard();
        Constraint guard = null;
        if (text != null) {
            guard = model.project.getElementsFactory().createConstraintInstance();
            guard.setName(Model.name(transition) + " guard");
            guard.setSpecification(Specifications.literal(model, text));
        }
        transition.setGuard(guard);
        if (old != null && transition.equals(old.getOwner())) {
            ModelElementsManager.getInstance().removeElement(old);
        }
    }

    private static OpaqueBehavior opaque(Model model, String name, Edits.Code code) {
        if (code == null) {
            return null;
        }
        OpaqueBehavior behavior = model.project.getElementsFactory().createOpaqueBehaviorInstance();
        behavior.setName(name);
        behavior.getLanguage().add(code.language());
        behavior.getBody().add(code.body());
        return behavior;
    }

    static Map<String, Object> set(String id, Edits.Behaviors request, Switches switches) {
        Model model = Model.open(request.projectId());
        if (request.isRunnable()) {
            switches.require(Switches.RUNNABLE_TEXT);
        }
        State state = state(model, Specifications.target(model, id));
        for (String slot : SLOTS) {
            if (request.codes().containsKey(slot)) {
                Specifications.requireOneLanguage(slot, behavior(state, slot));
            }
        }
        Specifications.requireEditable(model, state);
        Writes.change(model, "MCP set state behaviors", state, () -> request.codes().forEach((slot, code) -> {
            OpaqueBehavior behavior = opaque(model, Model.name(state) + " " + slot, code);
            switch (slot) {
                case "entry" -> state.setEntry(behavior);
                case "do" -> state.setDoActivity(behavior);
                default -> state.setExit(behavior);
            }
        }));
        return describe(state);
    }
}

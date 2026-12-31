package fakecameo;

import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.InputPin;
import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OpaqueAction;
import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OutputPin;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ControlFlow;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ObjectFlow;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Dependency;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralInteger;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralString;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralUnlimitedNatural;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.OpaqueExpression;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PackageImport;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.OpaqueBehavior;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.ChangeEvent;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.SignalEvent;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Extension;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ExtensionEnd;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition;
import java.util.List;

/**
 * Relationships for a delete to follow. A plugin of api_version 1 cannot make them, but the model it opens has them.
 * Built like the ones of P-REL-007, P-REL-008, P-REL-009, P-STM-001 and P-ELM-022.
 */
final class Relations {
    private Relations() {
    }

    private static FakeElement add(Class<? extends Element> type, String name, FakeElement owner) {
        return World.plant(type, name, owner);
    }

    private static FakeElement cls(String name, FakeElement owner) {
        return add(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, name, owner);
    }

    private static void between(FakeElement relationship, FakeElement source, FakeElement target) {
        relationship.link("source", source);
        relationship.link("target", target);
    }

    static void generalize(FakeElement special, FakeElement general) {
        between(add(Generalization.class, "", special), special, general);
    }

    /** As Cameo keeps a Composition: the part property in the whole, the other end in the Association (P-REL-001). */
    static FakeElement compose(FakeElement whole, FakeElement part, String prefix, FakeElement owner) {
        FakeElement property = add(Property.class, prefix + " part", whole);
        property.link("type", part);
        property.aggregation = AggregationKindEnum.COMPOSITE;
        FakeElement partProperty = World.anywhere("PartProperty");
        if (prefix.equals("block") && partProperty != null) {
            property.stereotypes.add(partProperty);                       // P-REL-005
        }
        FakeElement association = add(Association.class, prefix + " association", owner);
        FakeElement end = add(Property.class, prefix + " whole", association);
        end.link("type", whole);
        association.link("memberEnd", property, end);
        return association;
    }

    private static FakeElement[] pair(String name, FakeElement pkg) {
        return new FakeElement[] {cls(name + " owner", pkg), cls(name + " other", pkg)};
    }

    static void plant(FakeElement pkg) {
        FakeElement vehicle = cls("Vehicle", pkg);
        generalize(cls("Car", pkg), vehicle);
        add(Property.class, "spare", cls("Garage", pkg)).link("type", vehicle);

        between(add(Abstraction.class, "Engine to Need", pkg), cls("Engine", pkg), cls("Need", pkg));

        compose(cls("Whole", pkg), cls("Part", pkg), "plain", pkg);
        FakeElement block = World.find("Block", "SysML");
        if (block != null) {
            FakeElement whole = cls("Whole block", pkg);
            FakeElement part = cls("Part block", pkg);
            whole.stereotypes.add(block);
            part.stereotypes.add(block);
            compose(whole, part, "block", pkg);
            FakeElement[] mixed = pair("Mixed", pkg);                     // a Block with a plain Class as its part
            mixed[0].stereotypes.add(block);
            compose(mixed[0], mixed[1], "mixed", pkg);
            FakeElement[] face = pair("Face", pkg);                       // a Block with an InterfaceBlock as its part
            face[0].stereotypes.add(block);
            face[1].stereotypes.add(World.find("InterfaceBlock", "SysML"));
            compose(face[0], face[1], "face", pkg);
            FakeElement[] points = pair("Points", pkg);                   // a DirectedAssociation between two Blocks
            points[0].stereotypes.add(block);
            points[1].stereotypes.add(block);
            compose(points[0], points[1], "points", pkg).linked("memberEnd").get(0).aggregation = AggregationKindEnum.NONE;
        }

        FakeElement near = cls("Near", pkg);
        FakeElement far = cls("Far", pkg);
        for (String name : new String[] {"no whole", "shared", "part first"}) {
            FakeElement line = add(Association.class, name, pkg);
            FakeElement one = add(Property.class, name + " near", line);
            FakeElement other = add(Property.class, name + " far", line);
            one.link("type", near);
            other.link("type", far);
            line.link("memberEnd", one, other);
            // "part first": Far is the whole and Near its part, whatever the order of the ends.
            one.aggregation = name.equals("part first") ? AggregationKindEnum.COMPOSITE : one.aggregation;
            other.aggregation = name.equals("shared") ? AggregationKindEnum.SHARED : other.aggregation;
        }

        FakeElement system = cls("System", pkg);
        FakeElement connector = add(Connector.class, "link", system);
        for (String side : new String[] {"left", "right"}) {
            FakeElement property = add(Property.class, side, system);
            add(ConnectorEnd.class, "", connector).link("role", property);
        }

        FakeElement activity = add(Activity.class, "Drive", pkg);
        FakeElement read = add(OpaqueAction.class, "read", activity);
        FakeElement write = add(OpaqueAction.class, "write", activity);
        FakeElement out = add(OutputPin.class, "data out", read);
        FakeElement in = add(InputPin.class, "data in", write);
        between(add(ControlFlow.class, "read to write", activity), read, write);
        between(add(ObjectFlow.class, "data out to data in", activity), out, in);

        FakeElement shared = add(Activity.class, "Shared work", pkg);     // P-DGM-041
        FakeElement mine = add(ActivityPartition.class, "Mine", shared);
        FakeElement yours = add(ActivityPartition.class, "Yours", shared);
        FakeElement within = add(ActivityPartition.class, "Within yours", yours);
        FakeElement ask = add(OpaqueAction.class, "ask", shared);
        FakeElement answer = add(OpaqueAction.class, "answer", shared);
        ask.link("inPartition", mine);
        answer.link("inPartition", yours);
        add(OpaqueAction.class, "look up", shared).link("inPartition", within);
        FakeElement agree = add(OpaqueAction.class, "agree", shared);
        agree.link("inPartition", mine, yours);
        between(add(ControlFlow.class, "ask to answer", shared), ask, answer);
        FakeElement kept = add(ControlFlow.class, "answer to agree", shared);
        between(kept, answer, agree);
        kept.link("inPartition", mine);

        FakeElement region = add(Region.class, "Lamp region", add(StateMachine.class, "Lamp", pkg));
        FakeElement transition = add(Transition.class, "Off to On", region);
        between(transition, add(State.class, "Off", region), add(State.class, "On", region));
        FakeElement event = add(SignalEvent.class, "Go event", pkg);
        event.link("signal", add(Signal.class, "Go", pkg));
        add(Trigger.class, "Go trigger", transition).link("event", event);

        FakeElement noted = cls("Noted", pkg);
        FakeElement documentation = add(Comment.class, "", noted);
        documentation.body = "Same text.";
        documentation.link("annotated", noted);
        add(Comment.class, "", noted).body = "Same text.";

        FakeElement profile = add(Profile.class, "Marks", pkg);
        add(PackageImport.class, "", profile);
        between(add(ProfileApplication.class, "", pkg), pkg, profile);
        FakeElement mark = add(Stereotype.class, "mark", profile);
        FakeElement base = add(Property.class, "base_Class", mark);
        base.link("type", World.metaclass("Class"));
        FakeElement extension = add(Extension.class, "", profile);
        FakeElement end = add(ExtensionEnd.class, "extension_mark", extension);
        end.link("type", mark);
        extension.link("memberEnd", base, end);
    }

    /** Associations with ends in every arrangement, a stereotype's Extension, a UseCase with odd conditions, and Comments. */
    static void plantUses(FakeElement pkg) {
        FakeElement near = cls("Here", pkg);
        FakeElement far = cls("There", pkg);
        // Who owns the ends, and which of the Association's own ends can be navigated to all the same.
        for (String name : new String[] {"both own", "far of here", "near of there", "each other's", "far navigable", "near navigable", "both navigable",
                "both composite", "three ends", "far untyped"}) {
            FakeElement line = add(Association.class, name, pkg);
            line.byHand = true;
            boolean crossed = name.equals("each other's");
            FakeElement one = add(Property.class, name + " 1", crossed || name.equals("near of there") ? far : line);
            FakeElement two = add(Property.class, name + " 2", crossed || name.equals("far of here") ? near : line);
            one.link("type", near);
            if (!name.equals("far untyped")) {
                two.link("type", far);
            }
            line.link("memberEnd", one, two);
            if (name.equals("near navigable") || name.equals("both navigable")) {
                line.link("navigable", one);
            }
            if (name.equals("far navigable") || name.equals("both navigable")) {
                line.link("navigable", two);
            }
            if (name.equals("both composite")) {
                one.aggregation = AggregationKindEnum.COMPOSITE;
                two.aggregation = AggregationKindEnum.COMPOSITE;
            }
            if (name.equals("three ends")) {
                FakeElement three = add(Property.class, name + " 3", line);
                three.link("type", near);
                line.link("memberEnd", three);
            }
        }
        FakeElement needs = add(Dependency.class, "two clients", pkg);
        between(needs, near, far);
        needs.link("source", cls("Third", pkg));
        between(add(Dependency.class, "one client", pkg), near, far);

        FakeElement goals = add(UseCase.class, "Two goals", pkg);
        for (String goal : new String[] {"First goal.", "Second goal."}) {
            text(goal, add(Constraint.class, "Goal", goals), "specification");
        }
        FakeElement both = part(OpaqueExpression.class, "", add(Constraint.class, "Assumption", goals), "specification");
        both.values.put("body", List.of("One language.", "Another."));
        both.values.put("language", List.of("English", "OCL2.0"));
        FakeElement guarded = add(UseCase.class, "Checked", pkg);
        FakeElement rule = add(Constraint.class, "Pre Condition", guarded);
        text("It runs a script.", rule, "specification");
        rule.stereotypes.add(World.find("validationRule", "Validation Profile"));

        FakeElement note = add(Comment.class, "", pkg);
        note.body = "x".repeat(3000);
        note.link("annotated", near, World.find("validationRule", "Validation Profile"), goals.children.get(0).children.get(0));   // the last one is a text
    }

    private static FakeElement text(String text, FakeElement owner, String role) {
        FakeElement held = add(LiteralString.class, "", owner);
        held.values.put("value", text);
        owner.link(role, held);
        return held;
    }

    private static FakeElement part(Class<? extends Element> type, String name, FakeElement owner, String role) {
        FakeElement made = add(type, name, owner);
        owner.link(role, made);
        return made;
    }

    /** Built like the machines of P-STM-001 and P-STM-002, with texts that only a person or another tool put there. */
    static void plantMachine(FakeElement pkg) {
        FakeElement region = add(Region.class, "Gate region", add(StateMachine.class, "Gate", pkg));
        FakeElement shut = add(State.class, "Shut", region);
        FakeElement open = add(State.class, "Open", region);
        add(Pseudostate.class, "Way out", region);                        // an exit point (P-ELM-014)
        FakeElement event = add(SignalEvent.class, "Knock event", pkg);
        event.link("signal", add(Signal.class, "Knock", pkg));
        FakeElement opens = add(Transition.class, "opens", region);
        FakeElement shuts = add(Transition.class, "shuts", region);
        between(opens, shut, open);
        between(shuts, open, shut);
        add(Trigger.class, "knock to open", opens).link("event", event);
        add(Trigger.class, "knock to shut", shuts).link("event", event);
        FakeElement changed = add(ChangeEvent.class, "wind event", pkg);
        text("wind > 9", changed, "changeExpression");
        add(Trigger.class, "wind", shuts).link("event", changed);
        add(Trigger.class, "nothing yet", shuts);

        text("not locked", part(Constraint.class, "opens guard", opens, "guard"), "specification");
        FakeElement effect = part(OpaqueBehavior.class, "opens effect", opens, "effect");
        effect.values.put("body", List.of("ring()"));
        effect.values.put("language", List.of("Groovy"));
        FakeElement entry = part(OpaqueBehavior.class, "Open entry", open, "entry");
        entry.values.put("body", List.of("light(on)"));
        part(Activity.class, "Wave", open, "doActivity");

        FakeElement rule = add(Constraint.class, "two languages", pkg);
        FakeElement expression = part(OpaqueExpression.class, "", rule, "specification");
        expression.values.put("body", List.of("a > 0", "a gt 0"));
        expression.values.put("language", List.of("English", "OCL2.0"));
        add(Constraint.class, "empty rule", pkg);
    }

    /** Texts in two languages everywhere a client can set one. */
    static void plantLanguages(FakeElement pkg) {
        FakeElement region = add(Region.class, "Two region", add(StateMachine.class, "Two", pkg));
        FakeElement from = add(State.class, "From", region);
        FakeElement to = add(State.class, "To", region);
        FakeElement line = add(Transition.class, "crossing", region);
        between(line, from, to);
        twice(part(OpaqueExpression.class, "", part(Constraint.class, "crossing guard", line, "guard"), "specification"));
        twice(part(OpaqueBehavior.class, "crossing effect", line, "effect"));
        FakeElement event = add(ChangeEvent.class, "changed", pkg);
        twice(part(OpaqueExpression.class, "", event, "changeExpression"));
        add(Trigger.class, "changed", line).link("event", event);
        twice(part(OpaqueBehavior.class, "From entry", from, "entry"));
        twice(part(OpaqueBehavior.class, "From do", from, "doActivity"));
        twice(part(OpaqueBehavior.class, "From exit", from, "exit"));
        twice(part(OpaqueExpression.class, "", add(Constraint.class, "rule", pkg), "specification"));
        FakeElement activity = add(Activity.class, "Flowing", pkg);
        FakeElement flow = add(ControlFlow.class, "flow", activity);
        flow.link("source", add(OpaqueAction.class, "one", activity));
        flow.link("target", add(OpaqueAction.class, "other", activity));
        twice(part(OpaqueExpression.class, "", flow, "guard"));
        twice(part(OpaqueExpression.class, "", add(Constraint.class, "Goal", add(UseCase.class, "Aim", pkg)), "specification"));
    }

    private static void twice(FakeElement text) {
        text.values.put("body", List.of("first text", "second text"));
        text.values.put("language", List.of("English", "OCL2.0"));
    }

    /** Built like the stereotypes of P-STR-002 and P-STR-004, and two classes, of which "Tagged" has the stereotype. */
    static void plantLabels(FakeElement pkg) {
        FakeElement profile = add(Profile.class, "Labels", pkg);
        FakeElement kind = add(Enumeration.class, "Colour", profile);
        add(EnumerationLiteral.class, "red", kind);
        add(EnumerationLiteral.class, "blue", kind);
        FakeElement label = add(Stereotype.class, "label", profile);
        FakeElement extension = add(Extension.class, "", profile);
        Tags.extend(label, World.metaclass("Class"), add(Property.class, "", label), extension, add(ExtensionEnd.class, "", extension));
        for (String[] tag : new String[][] {{"count", "Integer"}, {"weight", "Real"}, {"checked", "Boolean"}, {"note", "String"}, {"notes", "String"}}) {
            add(Property.class, tag[0], label).link("type", World.primitive(tag[1]));
        }
        add(Property.class, "colour", label).link("type", kind);
        add(Property.class, "about", label).link("type", World.metaclass("Class"));
        FakeElement notes = label.children.stream().filter(c -> c.name.equals("notes")).findFirst().orElseThrow();
        part(LiteralInteger.class, "", notes, "lowerValue").values.put("value", 0);
        part(LiteralUnlimitedNatural.class, "", notes, "upperValue").values.put("value", -1);
        add(Property.class, "untyped", label);
        cls("Plain", pkg);
        cls("Tagged", pkg).stereotypes.add(label);
        add(Stereotype.class, "label", add(Profile.class, "Other labels", pkg));
    }
}

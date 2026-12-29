package fakecameo;

import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.InputPin;
import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OpaqueAction;
import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OutputPin;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ControlFlow;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ObjectFlow;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity;
import com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PackageImport;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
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
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition;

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
        FakeElement extension = add(Extension.class, "", profile);
        FakeElement end = add(ExtensionEnd.class, "extension_mark", extension);
        end.link("type", mark);
        extension.link("memberEnd", base, end);
    }
}

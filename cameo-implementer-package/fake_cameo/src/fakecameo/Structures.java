package fakecameo;

import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OpaqueAction;
import com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OutputPin;
import com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ControlFlow;
import com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity;
import com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition;
import com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows.InformationFlow;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.InstanceSpecification;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PackageImport;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property;
import com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd;
import com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port;
import com.nomagic.uml2.ext.magicdraw.deployments.mdartifacts.Artifact;
import com.nomagic.uml2.ext.magicdraw.deployments.mdnodes.Device;
import com.nomagic.uml2.ext.magicdraw.deployments.mdnodes.ExecutionEnvironment;
import com.nomagic.uml2.ext.magicdraw.deployments.mdnodes.Node;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile;
import com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine;
import com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition;
import java.awt.Rectangle;
import java.util.List;

/** What a person may have put into a model that a plugin of api_version 7 opens (contract 5.9). */
final class Structures {
    private Structures() {
    }

    private static FakeElement add(Class<? extends Element> type, String name, FakeElement owner) {
        return World.plant(type, name, owner);
    }

    private static FakeElement block(String name, FakeElement owner) {
        FakeElement made = add(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class, name, owner);
        FakeElement stereotype = World.find("Block", "SysML");
        if (stereotype != null) {
            made.stereotypes.add(stereotype);
        }
        return made;
    }

    private static FakeElement feature(Class<? extends Element> type, String name, FakeElement owner, FakeElement typedBy) {
        FakeElement made = add(type, name, owner);
        made.link("type", typedBy);
        made.aggregation = AggregationKindEnum.COMPOSITE;
        return made;
    }

    /** Role, part, role, part and so on; a part may be null. */
    private static FakeElement connector(String name, FakeElement owner, FakeElement... ends) {
        FakeElement made = add(Connector.class, name, owner);
        made.byHand = true;
        for (int i = 0; i < ends.length; i += 2) {
            FakeElement end = add(ConnectorEnd.class, "", made);
            end.link("role", ends[i]);
            if (ends[i + 1] != null) {
                end.link("partWithPort", ends[i + 1]);
            }
        }
        return made;
    }

    private static FakeElement flow(String name, FakeElement pkg, FakeElement source, FakeElement target, FakeElement conveyed) {
        FakeElement made = add(InformationFlow.class, name, pkg);
        made.link("source", source);
        made.link("target", target);
        made.link("conveyed", conveyed);
        return made;
    }

    private static View shape(View in, FakeElement element, int... place) {
        View made = in.holder(element).child(World.newId(), element, "shape", new Rectangle(place[0], place[1], place[2], place[3]));
        made.furnish();
        return made;
    }

    /** A package "Opened": a car with parts in parts, Connectors and flows in odd arrangements, and two diagrams, not loaded. */
    static void plant(FakeElement root) {
        synchronized (World.LOCK) {
            FakeElement pkg = add(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package.class, "Opened", root);
            FakeElement car = block("Car", pkg);
            FakeElement axle = block("Axle", pkg);
            FakeElement wheel = block("Wheel", pkg);
            FakeElement front = feature(Property.class, "front", car, axle);
            FakeElement rear = feature(Property.class, "rear", car, axle);
            FakeElement left = feature(Property.class, "left", axle, wheel);
            FakeElement mount = add(Port.class, "mount", axle);
            FakeElement hub = add(Port.class, "hub", wheel);

            FakeElement twice = connector("one port twice", car, mount, front, mount, rear);
            FakeElement pipe = connector("pipe", car, front, null, rear, null);
            connector("deep", car, hub, left, front, null);                       // P-REL-015: the way there is not recorded
            connector("one end", car, front, null);
            connector("three ends", car, front, null, rear, null, front, null);
            FakeElement loose = connector("no role", car, front, null);
            add(ConnectorEnd.class, "", loose);

            FakeElement fuel = add(Signal.class, "Fuel", pkg);
            FakeElement both = flow("two sources", pkg, front, rear, fuel);
            both.link("source", left);
            FakeElement pipes = flow("two connectors", pkg, front, rear, fuel);
            pipes.link("realizingConnector", twice, pipe);

            View drawing = World.plantDiagram("Car by hand", car, "SysML Internal Block Diagram");
            View one = shape(drawing, front, 60, 80, 420, 320);
            View other = shape(drawing, rear, 600, 80, 420, 320);
            View inner = shape(one, left, 120, 180, 160, 120);
            shape(inner, hub, 200, 292, 15, 15);
            shape(one, rear, 300, 180, 100, 60);                                  // an Axle has no part "rear"
            View from = shape(other, mount, 593, 200, 15, 15);
            View to = shape(one, mount, 472, 200, 15, 15);
            World.join(drawing, twice, from, to);                                 // drawn the other way round
            drawing.loaded = false;

            View ports = World.plantDiagram("Ports by hand", pkg, World.BDD);
            View box = shape(ports, wheel, 100, 100, 200, 140);
            shape(box, hub, 93, 150, 15, 15);
            shape(ports, axle, 500, 100, 200, 140);
            ports.loaded = false;
        }
    }

    private static FakeElement join(Class<? extends Element> type, String name, FakeElement owner, FakeElement source, FakeElement target) {
        FakeElement made = add(type, name, owner);
        made.link("source", source);
        made.link("target", target);
        return made;
    }

    private static void line(View holder, FakeElement line, View source, View target) {
        View made = holder.child(World.newId(), line, "path", source.bounds.union(target.bounds));
        made.client = source;
        made.supplier = target;
    }

    /** A package "Acted": lanes with nodes that were drawn and moved there, a line that lies in the swimlane, and a state outside its State. */
    static void plantBehavior(FakeElement root) {
        synchronized (World.LOCK) {
            FakeElement pkg = add(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package.class, "Acted", root);
            FakeElement drive = add(Activity.class, "Drive", pkg);
            FakeElement driver = add(ActivityPartition.class, "Driver", drive);
            FakeElement car = add(ActivityPartition.class, "Car", drive);
            FakeElement steer = add(OpaqueAction.class, "steer", drive);
            steer.link("inPartition", driver);
            add(OutputPin.class, "angle", steer);
            FakeElement both = add(OpaqueAction.class, "both", drive);
            both.link("inPartition", driver, car);
            FakeElement flow = join(ControlFlow.class, "steer to both", drive, steer, both);
            View drawing = World.plantDiagram("Drive by hand", drive, Lanes.ACTIVITY);
            View lanes = Lanes.plant(drawing, List.of(driver, car), true);
            lanes.moveTo(new java.awt.Point(40, 40));
            Lanes.resize(lanes, new java.awt.Dimension(400, 600));
            View first = shape(lanes.shapes().get(0), steer, 80, 120, 100, 26);
            View second = shape(lanes.shapes().get(1).cell, both, 280, 300, 100, 21);
            line(lanes, flow, first, second);
            drawing.loaded = false;

            FakeElement machine = add(StateMachine.class, "Light", pkg);
            FakeElement on = add(State.class, "On", add(Region.class, "Light region", machine));
            FakeElement inner = add(Region.class, "On region", on);
            FakeElement dim = add(State.class, "Dim", inner);
            FakeElement bright = add(State.class, "Bright", inner);
            FakeElement go = join(Transition.class, "go", inner, dim, bright);
            View states = World.plantDiagram("Light by hand", machine, "SysML State Machine Diagram");
            View outer = shape(states, on, 60, 80, 500, 300);
            View inside = shape(outer, dim, 100, 180, 100, 30);
            View outside = shape(states, bright, 700, 180, 100, 30);
            line(inside.parent, go, inside, outside);
            states.loaded = false;
        }
    }

    /** A package "Deployed" with one of each kind of element that a plugin cannot create. */
    static void plantNodes(FakeElement root) {
        synchronized (World.LOCK) {
            FakeElement pkg = add(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package.class, "Deployed", root);
            add(Artifact.class, "Some Artifact", pkg);
            add(Node.class, "Some Node", pkg);
            add(Device.class, "Some Device", pkg);
            add(ExecutionEnvironment.class, "Some ExecutionEnvironment", pkg);
            add(InstanceSpecification.class, "Some InstanceSpecification", pkg);
            FakeElement profile = add(Profile.class, "Own marks", pkg);
            add(PackageImport.class, "", profile);
            add(Stereotype.class, "Some Stereotype", profile);
        }
    }
}

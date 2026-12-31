package fakecameo;

import com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement;
import com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView;

/**
 * The classes of what is drawn. Only their simple names were seen (P-DGM-027, P-DGM-031, P-DGM-033, P-DGM-035 to -038), so these are not in Cameo's packages:
 * a plugin can ask for the simple name, and cannot compile against the class.
 */
final class Look {
    private Look() {
    }

    static ShapeElement of(View view) {
        return switch (view.element == null ? "" : view.element.kind) {
            case "" -> new TextBoxView(view);
            case "Class", "Activity", "StateMachine" -> new ClassView(view);
            case "Component" -> new ComponentView(view);
            case "DataType", "PrimitiveType" -> new DataTypeView(view);
            case "Enumeration" -> new EnumerationView(view);
            case "Interface" -> new InterfaceView(view);
            case "Package", "Profile", "Model" -> new PackageView(view);
            case "Property" -> new PartView(view);
            case "Port" -> new PortView(view);
            case "Signal" -> new SignalView(view);
            case "UseCase" -> new UseCaseView(view);
            case "Actor" -> new ActorView(view);
            case "Artifact" -> new ArtifactView(view);
            case "Node", "Device", "ExecutionEnvironment" -> new NodeView(view);
            case "OpaqueAction" -> new OpaqueActionView(view);
            case "CallBehaviorAction" -> new CallBehaviorActionView(view);
            case "DecisionNode", "MergeNode" -> new DecisionView(view);
            case "ForkNode", "JoinNode" -> new BarView(view);
            case "InitialNode", "FlowFinalNode", "ActivityFinalNode" -> new PseudoNodeView(view);
            case "InputPin", "OutputPin" -> new PinView(view);
            case "ActivityPartition" -> new SwimlaneHeaderView(view);
            case "State" -> new StateView(view);
            case "Pseudostate" -> new PseudoStateView(view);
            case "Lifeline" -> new SequenceLifelineView(view);
            case "InstanceSpecification" -> new InstanceSpecificationView(view);
            case "Stereotype" -> new StereotypeView(view);
            default -> new OtherView(view);
        };
    }

    static ShapeElement inner(View view, String look) {
        return switch (look) {
            case "ClassHeaderView" -> new ClassHeaderView(view);
            case "PartHeaderView" -> new PartHeaderView(view);
            case "PackageHeaderView" -> new PackageHeaderView(view);
            case "AbstractShapeWithLabelsInsideHeader" -> new AbstractShapeWithLabelsInsideHeader(view);
            case "CustomCompartmentView" -> new CustomCompartmentView(view);
            case "PortsCompartmentView" -> new PortsCompartmentView(view);
            case "StructureCompartmentView" -> new StructureCompartmentView(view);
            case "InnerElementsCompartmentView" -> new InnerElementsCompartmentView(view);
            case "AttributeView" -> new AttributeView(view);
            case "DiagramObjectViewContainer" -> new DiagramObjectViewContainer(view);
            case "ActivityObjectViewContainer" -> new ActivityObjectViewContainer(view);
            case "StateObjectViewContainer" -> new StateObjectViewContainer(view);
            case "SequenceObjectViewContainer" -> new SequenceObjectViewContainer(view);
            case "RegionsCompartmentView" -> new RegionsCompartmentView(view);
            case "RegionView" -> new RegionView(view);
            case "SwimlaneCellView" -> new SwimlaneCellView(view);
            case "SwimlaneView" -> new SwimlaneView(view);
            case "TextBoxView", "TextBoxView of flows" -> new TextBoxView(view);
            case "TextBoxWithIconView" -> new TextBoxWithIconView(view);
            case "RoleView" -> new RoleView(view);
            default -> throw new IllegalArgumentException(look);
        };
    }

    private static final class ActorView extends ShapeElement {
        ActorView(View view) {
            super(view);
        }
    }

    private static final class ArtifactView extends ShapeElement {
        ArtifactView(View view) {
            super(view);
        }
    }

    private static final class ClassView extends ShapeElement {
        ClassView(View view) {
            super(view);
        }
    }

    private static final class ComponentView extends ShapeElement {
        ComponentView(View view) {
            super(view);
        }
    }

    private static final class DataTypeView extends ShapeElement {
        DataTypeView(View view) {
            super(view);
        }
    }

    private static final class EnumerationView extends ShapeElement {
        EnumerationView(View view) {
            super(view);
        }
    }

    private static final class InstanceSpecificationView extends ShapeElement {
        InstanceSpecificationView(View view) {
            super(view);
        }
    }

    private static final class InterfaceView extends ShapeElement {
        InterfaceView(View view) {
            super(view);
        }
    }

    private static final class NodeView extends ShapeElement {
        NodeView(View view) {
            super(view);
        }
    }

    private static final class OtherView extends ShapeElement {
        OtherView(View view) {
            super(view);
        }
    }

    private static final class PackageView extends ShapeElement {
        PackageView(View view) {
            super(view);
        }
    }

    private static final class PartView extends ShapeElement {
        PartView(View view) {
            super(view);
        }
    }

    private static final class PortView extends ShapeElement {
        PortView(View view) {
            super(view);
        }
    }

    private static final class SignalView extends ShapeElement {
        SignalView(View view) {
            super(view);
        }
    }

    private static final class StereotypeView extends ShapeElement {
        StereotypeView(View view) {
            super(view);
        }
    }

    private static final class TextBoxView extends ShapeElement {
        TextBoxView(View view) {
            super(view);
        }
    }

    private static final class TextBoxWithIconView extends ShapeElement {
        TextBoxWithIconView(View view) {
            super(view);
        }
    }

    private static final class RoleView extends ShapeElement {
        RoleView(View view) {
            super(view);
        }
    }

    private static final class UseCaseView extends ShapeElement {
        UseCaseView(View view) {
            super(view);
        }
    }

    private static final class AbstractShapeWithLabelsInsideHeader extends ShapeElement {
        AbstractShapeWithLabelsInsideHeader(View view) {
            super(view);
        }
    }

    private static final class AttributeView extends ShapeElement {
        AttributeView(View view) {
            super(view);
        }
    }

    private static final class ClassHeaderView extends ShapeElement {
        ClassHeaderView(View view) {
            super(view);
        }
    }

    private static final class CustomCompartmentView extends ShapeElement {
        CustomCompartmentView(View view) {
            super(view);
        }
    }

    private static final class DiagramObjectViewContainer extends ShapeElement {
        DiagramObjectViewContainer(View view) {
            super(view);
        }
    }

    private static final class InnerElementsCompartmentView extends ShapeElement {
        InnerElementsCompartmentView(View view) {
            super(view);
        }
    }

    private static final class PackageHeaderView extends ShapeElement {
        PackageHeaderView(View view) {
            super(view);
        }
    }

    private static final class PartHeaderView extends ShapeElement {
        PartHeaderView(View view) {
            super(view);
        }
    }

    private static final class PortsCompartmentView extends ShapeElement {
        PortsCompartmentView(View view) {
            super(view);
        }
    }

    private static final class StructureCompartmentView extends ShapeElement {
        StructureCompartmentView(View view) {
            super(view);
        }
    }

    private static final class OpaqueActionView extends ShapeElement {
        OpaqueActionView(View view) {
            super(view);
        }
    }

    private static final class CallBehaviorActionView extends ShapeElement {
        CallBehaviorActionView(View view) {
            super(view);
        }
    }

    private static final class DecisionView extends ShapeElement {
        DecisionView(View view) {
            super(view);
        }
    }

    private static final class BarView extends ShapeElement {
        BarView(View view) {
            super(view);
        }
    }

    private static final class PseudoNodeView extends ShapeElement {
        PseudoNodeView(View view) {
            super(view);
        }
    }

    private static final class PinView extends ShapeElement {
        PinView(View view) {
            super(view);
        }
    }

    private static final class SwimlaneHeaderView extends ShapeElement {
        SwimlaneHeaderView(View view) {
            super(view);
        }
    }

    private static final class StateView extends ShapeElement {
        StateView(View view) {
            super(view);
        }
    }

    private static final class PseudoStateView extends ShapeElement {
        PseudoStateView(View view) {
            super(view);
        }
    }

    private static final class SequenceLifelineView extends ShapeElement {
        SequenceLifelineView(View view) {
            super(view);
        }
    }

    private static final class ActivityObjectViewContainer extends ShapeElement {
        ActivityObjectViewContainer(View view) {
            super(view);
        }
    }

    private static final class StateObjectViewContainer extends ShapeElement {
        StateObjectViewContainer(View view) {
            super(view);
        }
    }

    private static final class SequenceObjectViewContainer extends ShapeElement {
        SequenceObjectViewContainer(View view) {
            super(view);
        }
    }

    private static final class RegionsCompartmentView extends ShapeElement {
        RegionsCompartmentView(View view) {
            super(view);
        }
    }

    private static final class RegionView extends ShapeElement {
        RegionView(View view) {
            super(view);
        }
    }

    private static final class SwimlaneCellView extends ShapeElement {
        SwimlaneCellView(View view) {
            super(view);
        }
    }
}

package com.nomagic.uml2.impl;

import fakecameo.World;

/** Makes elements that belong to nothing until ModelElementsManager.addElement puts them somewhere. */
public class ElementsFactory {
    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package createPackageInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction createAbstractionInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Dependency createDependencyInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Dependency.class);
    }

    public com.nomagic.uml2.ext.magicdraw.mdusecases.Include createIncludeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.mdusecases.Include.class);
    }

    public com.nomagic.uml2.ext.magicdraw.mdusecases.Extend createExtendInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.mdusecases.Extend.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ControlFlow createControlFlowInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ControlFlow.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ObjectFlow createObjectFlowInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ObjectFlow.class);
    }

    public com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile createProfileInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile.class);
    }

    public com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype createStereotypeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class createClassInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property createPropertyInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property.class);
    }

    public com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port createPortInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdinterfaces.Interface createInterfaceInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdinterfaces.Interface.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity createActivityInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity.class);
    }

    public com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase createUseCaseInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase.class);
    }

    public com.nomagic.uml2.ext.magicdraw.mdusecases.Actor createActorInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.mdusecases.Actor.class);
    }

    public com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Interaction createInteractionInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Interaction.class);
    }

    public com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Lifeline createLifelineInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Lifeline.class);
    }

    public com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine createStateMachineInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine.class);
    }

    public com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region createRegionInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region.class);
    }

    public com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State createStateInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State.class);
    }

    public com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate createPseudostateInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType createDataTypeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType.class);
    }

    public com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal createSignalInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration createEnumerationInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration.class);
    }

    public com.nomagic.uml2.ext.magicdraw.components.mdbasiccomponents.Component createComponentInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.components.mdbasiccomponents.Component.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment createCommentInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint createConstraintInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint.class);
    }

    public com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.CallBehaviorAction createCallBehaviorActionInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.CallBehaviorAction.class);
    }

    public com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OpaqueAction createOpaqueActionInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OpaqueAction.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition createActivityPartitionInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.InitialNode createInitialNodeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.InitialNode.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityFinalNode createActivityFinalNodeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityFinalNode.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.FlowFinalNode createFlowFinalNodeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.FlowFinalNode.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.DecisionNode createDecisionNodeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.DecisionNode.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.MergeNode createMergeNodeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.MergeNode.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ForkNode createForkNodeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ForkNode.class);
    }

    public com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.JoinNode createJoinNodeInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.JoinNode.class);
    }

    public com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.InputPin createInputPinInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.InputPin.class);
    }

    public com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OutputPin createOutputPinInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OutputPin.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Operation createOperationInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Operation.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization createGeneralizationInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association createAssociationInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association.class);
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralString createLiteralStringInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralString.class);
    }

    public com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication createProfileApplicationInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication.class);
    }

    public com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition createTransitionInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition.class);
    }

    public com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger createTriggerInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger.class);
    }

    public com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.SignalEvent createSignalEventInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.SignalEvent.class);
    }

    public com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.ChangeEvent createChangeEventInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.ChangeEvent.class);
    }

    public com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.TimeEvent createTimeEventInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.TimeEvent.class);
    }

    public com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression createTimeExpressionInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression.class);
    }

    public com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.OpaqueBehavior createOpaqueBehaviorInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.OpaqueBehavior.class);
    }

    /** With its two ends (P-REL-007). */
    public com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector createConnectorInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector.class);
    }

    public com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows.InformationFlow createInformationFlowInstance() {
        return World.create(com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows.InformationFlow.class);
    }
}

"""What the fake Cameo assumes about Cameo's Java API, for P-ENV-002.

Made from the fake's sources by `python -m tests.test_fake_api`; do not edit by hand."""
FAKE_API = """\
type com.nomagic.magicdraw.commands.CommandHistory class -
method void undo() -
type com.nomagic.magicdraw.core.Application class -
method static com.nomagic.magicdraw.core.Application getInstance() -
method com.nomagic.magicdraw.core.Project getProject() -
type com.nomagic.magicdraw.core.Project class -
method java.lang.String getName() -
method java.lang.String getFileName() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package getPrimaryModel() -
method com.nomagic.magicdraw.uml.BaseElement getElementByID(java.lang.String) -
method com.nomagic.uml2.impl.ElementsFactory getElementsFactory() -
method com.nomagic.magicdraw.commands.CommandHistory getCommandHistory() -
type com.nomagic.magicdraw.core.ProjectUtilities class -
method static boolean isElementInAttachedProject(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) -
type com.nomagic.magicdraw.openapi.uml.ModelElementsManager class -
method static com.nomagic.magicdraw.openapi.uml.ModelElementsManager getInstance() -
method void addElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method void removeElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
type com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException class java.lang.Exception
type com.nomagic.magicdraw.openapi.uml.SessionManager class -
method static com.nomagic.magicdraw.openapi.uml.SessionManager getInstance() -
method void createSession(com.nomagic.magicdraw.core.Project,java.lang.String) -
method void closeSession(com.nomagic.magicdraw.core.Project) -
method void cancelSession(com.nomagic.magicdraw.core.Project) -
method boolean isSessionCreated(com.nomagic.magicdraw.core.Project) -
type com.nomagic.magicdraw.plugins.Plugin class -
method void init() -
method boolean close() -
method boolean isSupported() -
type com.nomagic.magicdraw.uml.BaseElement interface -
type com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper class -
method static com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype getStereotype(com.nomagic.magicdraw.core.Project,java.lang.String,java.lang.String) -
method static com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package getProfileForStereotype(com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype) -
method static void addStereotype(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype) -
method static java.util.List<com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype> getStereotypes(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) -
type com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.CallBehaviorAction interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.InputPin interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OpaqueAction interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OutputPin interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityFinalNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.InitialNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity interface com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior
type com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.DecisionNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.FlowFinalNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ForkNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.JoinNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.MergeNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdmodels.Model interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package
type com.nomagic.uml2.ext.magicdraw.classes.mdinterfaces.Interface interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element interface com.nomagic.magicdraw.uml.BaseElement
method java.lang.String getID() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element getOwner() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> getOwnedElement() -
method org.eclipse.emf.ecore.EClass eClass() -
method boolean isEditable() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
method java.lang.String getName() -
method void setName(java.lang.String) -
method java.lang.String getQualifiedName() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.OpaqueExpression interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Operation interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PackageImport interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StringTaggedValue interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.components.mdbasiccomponents.Component interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class
type com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property
type com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package
type com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class
type com.nomagic.uml2.ext.magicdraw.mdusecases.Actor interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind getKind() -
method void setKind(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind) -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind interface -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum class com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind
constant INITIAL
constant EXITPOINT
method java.lang.String toString() -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine interface com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region> getRegion() -
type com.nomagic.uml2.impl.ElementsFactory class -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package createPackageInstance() -
method com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile createProfileInstance() -
method com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype createStereotypeInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class createClassInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property createPropertyInstance() -
method com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port createPortInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdinterfaces.Interface createInterfaceInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity createActivityInstance() -
method com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase createUseCaseInstance() -
method com.nomagic.uml2.ext.magicdraw.mdusecases.Actor createActorInstance() -
method com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine createStateMachineInstance() -
method com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region createRegionInstance() -
method com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State createStateInstance() -
method com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate createPseudostateInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType createDataTypeInstance() -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal createSignalInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration createEnumerationInstance() -
method com.nomagic.uml2.ext.magicdraw.components.mdbasiccomponents.Component createComponentInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment createCommentInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint createConstraintInstance() -
method com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.CallBehaviorAction createCallBehaviorActionInstance() -
method com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OpaqueAction createOpaqueActionInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition createActivityPartitionInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.InitialNode createInitialNodeInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityFinalNode createActivityFinalNodeInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.FlowFinalNode createFlowFinalNodeInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.DecisionNode createDecisionNodeInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.MergeNode createMergeNodeInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ForkNode createForkNodeInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.JoinNode createJoinNodeInstance() -
method com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.InputPin createInputPinInstance() -
method com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OutputPin createOutputPinInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Operation createOperationInstance() -
type org.eclipse.emf.ecore.EClass interface -
method java.lang.String getName() -
"""

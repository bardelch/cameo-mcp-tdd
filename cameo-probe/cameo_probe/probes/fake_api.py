"""What the fake Cameo assumes about Cameo's Java API, for P-ENV-002.

Made from the fake's sources by `python -m tests.test_fake_api`; do not edit by hand."""
FAKE_API = """\
type com.nomagic.ci.persistence.IProject interface -
type com.nomagic.generictable.GenericTableManager class -
method static com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram createGenericTable(com.nomagic.magicdraw.core.Project,java.lang.String) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method static void setTableElementTypes(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram,java.util.List) -
method static void setScope(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram,java.util.Collection) -
method static void addColumnsById(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram,java.util.List) -
method static java.util.Map<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element, java.util.Map<java.lang.String, com.nomagic.magicdraw.properties.Property>> getCellValues(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram) -
method static com.nomagic.magicdraw.properties.Property getCellValue(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,java.lang.String) -
type com.nomagic.magicdraw.annotation.Annotation class -
constant DEBUG
constant INFO
constant WARNING
constant ERROR
constant FATAL
method static com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral getSeverityLevel(com.nomagic.magicdraw.core.Project,java.lang.String) -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral getSeverity() -
method java.lang.String getText() -
type com.nomagic.magicdraw.commands.CommandHistory class -
method void undo() -
type com.nomagic.magicdraw.core.Application class -
method static com.nomagic.magicdraw.core.Application getInstance() -
method com.nomagic.magicdraw.core.Project getProject() -
method com.nomagic.magicdraw.core.GUILog getGUILog() -
method com.nomagic.magicdraw.ui.MainFrame getMainFrame() -
method com.nomagic.magicdraw.core.project.ProjectsManager getProjectsManager() -
type com.nomagic.magicdraw.core.GUILog class -
method void log(java.lang.String) -
type com.nomagic.magicdraw.core.Project class -
method java.lang.String getName() -
method java.lang.String getFileName() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package getPrimaryModel() -
method com.nomagic.magicdraw.uml.BaseElement getElementByID(java.lang.String) -
method com.nomagic.uml2.impl.ElementsFactory getElementsFactory() -
method com.nomagic.magicdraw.commands.CommandHistory getCommandHistory() -
method java.util.Collection<com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement> getDiagrams() -
method com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement getDiagram(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram) -
method com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement getActiveDiagram() -
method boolean isDirty() -
method boolean isRemote() -
type com.nomagic.magicdraw.core.ProjectUtilities class -
method static boolean isElementInAttachedProject(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) -
method static com.nomagic.ci.persistence.IProject getProject(org.eclipse.emf.ecore.EObject) -
method static boolean isStandardSystemProfile(com.nomagic.ci.persistence.IProject) -
type com.nomagic.magicdraw.core.project.ProjectDescriptor interface -
type com.nomagic.magicdraw.core.project.ProjectDescriptorsFactory class -
method static com.nomagic.magicdraw.core.project.ProjectDescriptor getDescriptorForProject(com.nomagic.magicdraw.core.Project) -
type com.nomagic.magicdraw.core.project.ProjectsManager class -
method boolean saveProject(com.nomagic.magicdraw.core.project.ProjectDescriptor,boolean) -
type com.nomagic.magicdraw.dependencymatrix.configuration.MatrixDataHelper class -
method static com.nomagic.magicdraw.dependencymatrix.datamodel.MatrixData buildMatrix(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram) -
type com.nomagic.magicdraw.dependencymatrix.datamodel.ElementNode class -
method java.lang.protected ElementNode(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,boolean) -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element getElement() -
method boolean isReal() -
type com.nomagic.magicdraw.dependencymatrix.datamodel.MatrixData interface -
method java.util.Collection<com.nomagic.magicdraw.dependencymatrix.datamodel.ElementNode> getRowNodes() -
method java.util.Collection<com.nomagic.magicdraw.dependencymatrix.datamodel.ElementNode> getColumnNodes() -
method com.nomagic.magicdraw.dependencymatrix.datamodel.cell.AbstractMatrixCell getValue(com.nomagic.magicdraw.dependencymatrix.datamodel.ElementNode,com.nomagic.magicdraw.dependencymatrix.datamodel.ElementNode) -
type com.nomagic.magicdraw.dependencymatrix.datamodel.cell.AbstractMatrixCell class -
method java.util.Collection<com.nomagic.magicdraw.dependencymatrix.datamodel.cell.DependencyEntry> getDependencies() -
type com.nomagic.magicdraw.dependencymatrix.datamodel.cell.DependencyEntry class -
method java.lang.protected DependencyEntry(java.util.List) -
method java.util.List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> getCause() -
type com.nomagic.magicdraw.dependencymatrix.persistence.FilterSettings class -
method java.util.List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> getElementTypes() -
method void setElementTypes(java.util.List) -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> getScopeRoots() -
method void setScope(java.util.Collection) -
method java.lang.String getQueryExpression() -
method java.util.List<java.lang.String> getPropertyFilter() -
type com.nomagic.magicdraw.dependencymatrix.persistence.MatrixSettings class -
method java.util.List<java.lang.String> getDependencyCriteria() -
method void setDependencyCriteria(java.util.List) -
method boolean isWholeModelTakenAsScope() -
type com.nomagic.magicdraw.dependencymatrix.persistence.PersistenceManager class -
method com.nomagic.magicdraw.dependencymatrix.persistence.MatrixSettings getMatrixSettings() -
method com.nomagic.magicdraw.dependencymatrix.persistence.FilterSettings getRowSettings() -
method com.nomagic.magicdraw.dependencymatrix.persistence.FilterSettings getColumnSettings() -
type com.nomagic.magicdraw.export.image.ImageExporter class -
method static java.awt.image.BufferedImage export(com.nomagic.magicdraw.uml.symbols.AbstractDiagramPresentationElement,boolean,int) java.io.IOException
type com.nomagic.magicdraw.openapi.uml.ModelElementsManager class -
method static com.nomagic.magicdraw.openapi.uml.ModelElementsManager getInstance() -
method void addElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method void moveElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram createDiagram(java.lang.String,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram createDiagram(java.lang.String,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace,boolean,boolean) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method void removeElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
type com.nomagic.magicdraw.openapi.uml.PresentationElementsManager class -
method static com.nomagic.magicdraw.openapi.uml.PresentationElementsManager getInstance() -
method com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement createShapeElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.magicdraw.uml.symbols.PresentationElement) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement createShapeElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.magicdraw.uml.symbols.PresentationElement,boolean) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement createShapeElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.magicdraw.uml.symbols.PresentationElement,boolean,java.awt.Point) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView createSwimlane(java.util.List,java.util.List,com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method com.nomagic.magicdraw.uml.symbols.paths.PathElement createPathElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.magicdraw.uml.symbols.PresentationElement,com.nomagic.magicdraw.uml.symbols.PresentationElement) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method void reshapeShapeElement(com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement,java.awt.Rectangle) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method void movePresentationElement(com.nomagic.magicdraw.uml.symbols.PresentationElement,com.nomagic.magicdraw.uml.symbols.PresentationElement,java.awt.Point) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method void changePathBreakPoints(com.nomagic.magicdraw.uml.symbols.paths.PathElement,java.util.List) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method void resetLabelPositions(com.nomagic.magicdraw.uml.symbols.paths.PathElement) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method com.nomagic.magicdraw.properties.PropertyManager getPropertyManager(com.nomagic.magicdraw.uml.symbols.PresentationElement) -
method void setPresentationElementProperties(com.nomagic.magicdraw.uml.symbols.PresentationElement,com.nomagic.magicdraw.properties.PropertyManager) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
method void deletePresentationElement(com.nomagic.magicdraw.uml.symbols.PresentationElement) com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException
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
type com.nomagic.magicdraw.properties.AbstractChoiceProperty class com.nomagic.magicdraw.properties.Property
method java.util.List getChoice() -
type com.nomagic.magicdraw.properties.BooleanProperty class com.nomagic.magicdraw.properties.Property
type com.nomagic.magicdraw.properties.ChoiceProperty class com.nomagic.magicdraw.properties.AbstractChoiceProperty
type com.nomagic.magicdraw.properties.ColorProperty class com.nomagic.magicdraw.properties.Property
type com.nomagic.magicdraw.properties.FontProperty class com.nomagic.magicdraw.properties.Property
type com.nomagic.magicdraw.properties.NumberProperty class com.nomagic.magicdraw.properties.Property
type com.nomagic.magicdraw.properties.Property class java.lang.Cloneable
method java.lang.String getID() -
method java.lang.String getName() -
method java.lang.Object getValue() -
method void setValue(java.lang.Object) -
method com.nomagic.magicdraw.properties.Property clone() -
type com.nomagic.magicdraw.properties.PropertyManager class java.lang.Cloneable
method java.util.List<com.nomagic.magicdraw.properties.Property> getProperties() -
method com.nomagic.magicdraw.properties.Property getProperty(java.lang.String) -
method com.nomagic.magicdraw.properties.PropertyManager clone() -
type com.nomagic.magicdraw.properties.StringProperty class com.nomagic.magicdraw.properties.Property
type com.nomagic.magicdraw.ui.MainFrame class -
method com.nomagic.magicdraw.ui.browser.Browser getBrowser() -
type com.nomagic.magicdraw.ui.browser.Browser class -
method com.nomagic.magicdraw.ui.browser.ContainmentTree getContainmentTree() -
type com.nomagic.magicdraw.ui.browser.ContainmentTree class com.nomagic.magicdraw.ui.browser.Tree
type com.nomagic.magicdraw.ui.browser.Node class javax.swing.tree.DefaultMutableTreeNode
method java.lang.Object getUserObject() -
type com.nomagic.magicdraw.ui.browser.Tree class -
type com.nomagic.magicdraw.uml.BaseElement interface -
method java.lang.String getID() -
type com.nomagic.magicdraw.uml.DiagramType class -
method java.lang.String getType() -
type com.nomagic.magicdraw.uml.symbols.AbstractDiagramPresentationElement class com.nomagic.magicdraw.uml.symbols.PresentationElement
method boolean isLoaded() -
method void ensureLoaded() -
method boolean layout(boolean) -
type com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement class com.nomagic.magicdraw.uml.symbols.AbstractDiagramPresentationElement
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram getDiagram() -
method com.nomagic.magicdraw.uml.DiagramType getDiagramType() -
type com.nomagic.magicdraw.uml.symbols.NoRectangleDefinedException class java.lang.RuntimeException
type com.nomagic.magicdraw.uml.symbols.PresentationElement class com.nomagic.magicdraw.uml.BaseElement
method java.lang.String getID() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element getElement() -
method java.lang.String getName() -
method com.nomagic.magicdraw.uml.symbols.PresentationElement getParent() -
method java.util.List<com.nomagic.magicdraw.uml.symbols.PresentationElement> getPresentationElements() -
method java.awt.Rectangle getBounds() -
method java.util.List<com.nomagic.magicdraw.uml.symbols.PresentationElement> getSelected() -
method void setSelected(java.util.List) -
method boolean isEditable() -
type com.nomagic.magicdraw.uml.symbols.layout.Layouting class -
method static boolean layout(com.nomagic.magicdraw.uml.symbols.AbstractDiagramPresentationElement) -
type com.nomagic.magicdraw.uml.symbols.paths.PathConnector class com.nomagic.magicdraw.uml.symbols.PresentationElement
type com.nomagic.magicdraw.uml.symbols.paths.PathElement class com.nomagic.magicdraw.uml.symbols.paths.PathConnector
method com.nomagic.magicdraw.uml.symbols.PresentationElement getClient() -
method com.nomagic.magicdraw.uml.symbols.PresentationElement getSupplier() -
type com.nomagic.magicdraw.uml.symbols.shapes.DiagramFrameView class com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement
type com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement class com.nomagic.magicdraw.uml.symbols.paths.PathConnector
type com.nomagic.magicdraw.uml.symbols.shapes.SwimlaneView class com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement
type com.nomagic.magicdraw.uml.symbols.shapes.TreeView class com.nomagic.magicdraw.uml.symbols.shapes.ShapeElement
type com.nomagic.magicdraw.validation.RuleViolationResult class -
method com.nomagic.magicdraw.annotation.Annotation getAnnotation() -
method com.nomagic.magicdraw.uml.BaseElement getElement() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint getRule() -
method java.lang.String getErrorMessage() -
method boolean isIgnored() -
type com.nomagic.magicdraw.validation.ValidationHelper class -
method static java.util.Collection<com.nomagic.magicdraw.validation.RuleViolationResult> validate(com.nomagic.magicdraw.validation.ValidationRunData,java.lang.String,com.nomagic.task.ProgressStatus) -
type com.nomagic.magicdraw.validation.ValidationRunData class -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package> getSuites() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral getSeverity() -
method boolean isExcludeReadOnly() -
method void setAddElementsRecursively(boolean) -
method boolean isAddElementsRecursively() -
method void setEnableSettingsDialog(boolean) -
method boolean isEnableSettingsDialog() -
type com.nomagic.task.ProgressStatus interface -
type com.nomagic.uml2.ext.jmi.helpers.CoreHelper class -
method static com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element getClientElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) -
method static com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element getSupplierElement(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) -
method static java.lang.String getComment(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) -
method static void setComment(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,java.lang.String) -
method static void setMultiplicity(java.lang.String,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.MultiplicityElement) -
type com.nomagic.uml2.ext.jmi.helpers.ModelHelper class com.nomagic.uml2.ext.jmi.helpers.CoreHelper
type com.nomagic.uml2.ext.jmi.helpers.StereotypesHelper class -
method static com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype getStereotype(com.nomagic.magicdraw.core.Project,java.lang.String,java.lang.String) -
method static com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package getProfileForStereotype(com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype) -
method static void addStereotype(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype) -
method static java.util.List<com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype> getStereotypes(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) -
method static java.util.Collection<com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype> getAllStereotypes(com.nomagic.magicdraw.core.Project) -
method static java.util.Collection<com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile> getAllProfiles(com.nomagic.magicdraw.core.Project) -
method static java.util.List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> getStereotypedElements(com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype) -
method static boolean canApplyStereotype(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype) -
method static com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class getMetaClassByName(com.nomagic.magicdraw.core.Project,java.lang.String) -
method static java.util.List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class> getBaseClasses(com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype) -
method static void setBaseClasses(com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype,java.util.Collection) -
method static java.util.Set<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property> getPropertiesWithDerived(com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype) -
method static java.util.List<java.lang.Object> getStereotypePropertyValue(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype,java.lang.String) -
method static void setStereotypePropertyValue(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype,java.lang.String,java.lang.Object) -
method static void clearStereotypeProperty(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element,com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype,java.lang.String) -
type com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.CallBehaviorAction interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior getBehavior() -
method void setBehavior(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior) -
type com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.InputPin interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OpaqueAction interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.actions.mdbasicactions.OutputPin interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode getSource() -
method void setSource(com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode) -
method com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode getTarget() -
method void setTarget(com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode) -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition> getInPartition() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification getGuard() -
method void setGuard(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification) -
type com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityFinalNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ControlFlow interface com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge
type com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.InitialNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ObjectFlow interface com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge
type com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity interface com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior
type com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge> getIncoming() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge> getOutgoing() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition> getInPartition() -
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ActivityPartition interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode> getNode() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ActivityEdge> getEdge() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element getRepresents() -
method void setRepresents(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element) -
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.DecisionNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.FlowFinalNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.ForkNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.JoinNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.activities.mdintermediateactivities.MergeNode interface com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.ActivityNode
type com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows.InformationFlow interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement> getInformationSource() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement> getInformationTarget() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier> getConveyed() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector> getRealizingConnector() -
type com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdmodels.Model interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package
type com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction interface com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Dependency
type com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Dependency interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement> getClient() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement> getSupplier() -
type com.nomagic.uml2.ext.magicdraw.classes.mdinterfaces.Interface interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKind interface -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKindEnum class com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKind
constant NONE
constant SHARED
constant COMPOSITE
method java.lang.String toString() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Relationship
method java.util.List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property> getMemberEnd() -
method java.util.List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property> getOwnedEnd() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property> getNavigableOwnedEnd() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.BooleanTaggedValue interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier> getGeneral() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization> getGeneralization() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization> get_generalizationOfGeneral() -
method boolean isAbstract() -
method void setAbstract(boolean) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Comment interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> getAnnotatedElement() -
method java.lang.String getBody() -
method void setBody(java.lang.String) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification getSpecification() -
method void setSpecification(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Relationship
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> getSource() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> getTarget() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element interface com.nomagic.magicdraw.uml.BaseElement,org.eclipse.emf.ecore.EObject
method java.lang.String getID() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element getOwner() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element> getOwnedElement() -
method org.eclipse.emf.ecore.EClass eClass() -
method boolean isEditable() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Relationship> get_relationshipOfRelatedElement() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship> get_directedRelationshipOfSource() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship> get_directedRelationshipOfTarget() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ElementTaggedValue interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Enumeration interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType
method java.util.List<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral> getOwnedLiteral() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.EnumerationLiteral interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.InstanceSpecification
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier getSpecific() -
method void setSpecific(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier) -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier getGeneral() -
method void setGeneral(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.InstanceSpecification interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.IntegerTaggedValue interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralInteger interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralSpecification
method int getValue() -
method void setValue(int) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralSpecification interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralString interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralSpecification
method java.lang.String getValue() -
method void setValue(java.lang.String) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralUnlimitedNatural interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralSpecification
method int getValue() -
method void setValue(int) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.MultiplicityElement interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
method int getLower() -
method int getUpper() -
method boolean isOrdered() -
method void setOrdered(boolean) -
method boolean isUnique() -
method void setUnique(boolean) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
method java.lang.String getName() -
method void setName(java.lang.String) -
method java.lang.String getQualifiedName() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKind getVisibility() -
method void setVisibility(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKind) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.OpaqueExpression interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification
method java.util.List<java.lang.String> getBody() -
method java.util.List<java.lang.String> getLanguage() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Operation interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication> getProfileApplication() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PackageImport interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.PrimitiveType interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DataType
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property interface com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StructuralFeature
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association getAssociation() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKind getAggregation() -
method void setAggregation(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.AggregationKind) -
method boolean isComposite() -
method boolean isDerived() -
method void setDerived(boolean) -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd> get_connectorEndOfPartWithPort() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.RealTaggedValue interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Relationship interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StringTaggedValue interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.StructuralFeature interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TypedElement,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.MultiplicityElement
method boolean isReadOnly() -
method void setReadOnly(boolean) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TaggedValue interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TypedElement> get_typedElementOfType() -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TypedElement interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type getType() -
method void setType(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Type) -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKind interface -
type com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKindEnum class com.nomagic.uml2.ext.magicdraw.classes.mdkernel.VisibilityKind
constant PUBLIC
constant PRIVATE
constant PROTECTED
constant PACKAGE
method java.lang.String toString() -
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.OpaqueBehavior interface com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior
method java.util.List<java.lang.String> getBody() -
method java.util.List<java.lang.String> getLanguage() -
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.ChangeEvent interface com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Event
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification getChangeExpression() -
method void setChangeExpression(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification) -
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Event interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger> get_triggerOfEvent() -
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.SignalEvent interface com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Event
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal getSignal() -
method void setSignal(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Signal) -
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.TimeEvent interface com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Event
method boolean isRelative() -
method void setRelative(boolean) -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression getWhen() -
method void setWhen(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression) -
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Event getEvent() -
method void setEvent(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Event) -
type com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification getExpr() -
method void setExpr(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.ValueSpecification) -
type com.nomagic.uml2.ext.magicdraw.components.mdbasiccomponents.Component interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class
type com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.TypedElement
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd> getEnd() -
type com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method java.util.List<com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd> getEnd() -
type com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectorEnd interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element
method com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement getRole() -
method void setRole(com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement) -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property getPartWithPort() -
method void setPartWithPort(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property) -
type com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property
method boolean isConjugated() -
method void setConjugated(boolean) -
method boolean isService() -
method void setService(boolean) -
method boolean isBehavior() -
method void setBehavior(boolean) -
type com.nomagic.uml2.ext.magicdraw.deployments.mdartifacts.Artifact interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.deployments.mdnodes.Device interface com.nomagic.uml2.ext.magicdraw.deployments.mdnodes.Node
type com.nomagic.uml2.ext.magicdraw.deployments.mdnodes.ExecutionEnvironment interface com.nomagic.uml2.ext.magicdraw.deployments.mdnodes.Node
type com.nomagic.uml2.ext.magicdraw.deployments.mdnodes.Node interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class
type com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Interaction interface com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior
type com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Lifeline interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement getRepresents() -
method void setRepresents(com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.ConnectableElement) -
type com.nomagic.uml2.ext.magicdraw.mdprofiles.Extension interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association
type com.nomagic.uml2.ext.magicdraw.mdprofiles.ExtensionEnd interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property
type com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package
type com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship
method com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile getAppliedProfile() -
method void setAppliedProfile(com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile) -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package getApplyingPackage() -
method void setApplyingPackage(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package) -
type com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class
type com.nomagic.uml2.ext.magicdraw.mdusecases.Actor interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
type com.nomagic.uml2.ext.magicdraw.mdusecases.Extend interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship
method com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase getExtension() -
method void setExtension(com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase) -
method com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase getExtendedCase() -
method void setExtendedCase(com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase) -
type com.nomagic.uml2.ext.magicdraw.mdusecases.Include interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement,com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship
method com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase getIncludingCase() -
method void setIncludingCase(com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase) -
method com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase getAddition() -
method void setAddition(com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase) -
type com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Classifier> getSubject() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.mdusecases.Include> getInclude() -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Pseudostate interface com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex
method com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind getKind() -
method void setKind(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind) -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind interface -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKindEnum class com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.PseudostateKind
constant INITIAL
constant EXITPOINT
method java.lang.String toString() -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.State interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace,com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior getEntry() -
method void setEntry(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior) -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior getDoActivity() -
method void setDoActivity(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior) -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior getExit() -
method void setExit(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior) -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.StateMachine interface com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Region> getRegion() -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Namespace
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger> getTrigger() -
method com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex getSource() -
method void setSource(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex) -
method com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex getTarget() -
method void setTarget(com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex) -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint getGuard() -
method void setGuard(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Constraint) -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior getEffect() -
method void setEffect(com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.Behavior) -
type com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Vertex interface com.nomagic.uml2.ext.magicdraw.classes.mdkernel.NamedElement
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition> getIncoming() -
method java.util.Collection<com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition> getOutgoing() -
type com.nomagic.uml2.impl.ElementsFactory class -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package createPackageInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Abstraction createAbstractionInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mddependencies.Dependency createDependencyInstance() -
method com.nomagic.uml2.ext.magicdraw.mdusecases.Include createIncludeInstance() -
method com.nomagic.uml2.ext.magicdraw.mdusecases.Extend createExtendInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ControlFlow createControlFlowInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdbasicactivities.ObjectFlow createObjectFlowInstance() -
method com.nomagic.uml2.ext.magicdraw.mdprofiles.Profile createProfileInstance() -
method com.nomagic.uml2.ext.magicdraw.mdprofiles.Stereotype createStereotypeInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Class createClassInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Property createPropertyInstance() -
method com.nomagic.uml2.ext.magicdraw.compositestructures.mdports.Port createPortInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdinterfaces.Interface createInterfaceInstance() -
method com.nomagic.uml2.ext.magicdraw.activities.mdfundamentalactivities.Activity createActivityInstance() -
method com.nomagic.uml2.ext.magicdraw.mdusecases.UseCase createUseCaseInstance() -
method com.nomagic.uml2.ext.magicdraw.mdusecases.Actor createActorInstance() -
method com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Interaction createInteractionInstance() -
method com.nomagic.uml2.ext.magicdraw.interactions.mdbasicinteractions.Lifeline createLifelineInstance() -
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
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Generalization createGeneralizationInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Association createAssociationInstance() -
method com.nomagic.uml2.ext.magicdraw.classes.mdkernel.LiteralString createLiteralStringInstance() -
method com.nomagic.uml2.ext.magicdraw.mdprofiles.ProfileApplication createProfileApplicationInstance() -
method com.nomagic.uml2.ext.magicdraw.statemachines.mdbehaviorstatemachines.Transition createTransitionInstance() -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.Trigger createTriggerInstance() -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.SignalEvent createSignalEventInstance() -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.ChangeEvent createChangeEventInstance() -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications.TimeEvent createTimeEventInstance() -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdsimpletime.TimeExpression createTimeExpressionInstance() -
method com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdbasicbehaviors.OpaqueBehavior createOpaqueBehaviorInstance() -
method com.nomagic.uml2.ext.magicdraw.compositestructures.mdinternalstructures.Connector createConnectorInstance() -
method com.nomagic.uml2.ext.magicdraw.auxiliaryconstructs.mdinformationflows.InformationFlow createInformationFlowInstance() -
type org.eclipse.emf.common.util.EList interface java.util.List
type org.eclipse.emf.ecore.EClass interface -
method java.lang.String getName() -
method org.eclipse.emf.common.util.EList<org.eclipse.emf.ecore.EClass> getEAllSuperTypes() -
method org.eclipse.emf.common.util.EList<org.eclipse.emf.ecore.EStructuralFeature> getEAllStructuralFeatures() -
type org.eclipse.emf.ecore.EObject interface -
method org.eclipse.emf.ecore.EClass eClass() -
method java.lang.Object eGet(org.eclipse.emf.ecore.EStructuralFeature) -
method boolean eIsSet(org.eclipse.emf.ecore.EStructuralFeature) -
type org.eclipse.emf.ecore.EReference interface org.eclipse.emf.ecore.EStructuralFeature
method boolean isContainment() -
method boolean isContainer() -
type org.eclipse.emf.ecore.EStructuralFeature interface -
method java.lang.String getName() -
method boolean isDerived() -
"""

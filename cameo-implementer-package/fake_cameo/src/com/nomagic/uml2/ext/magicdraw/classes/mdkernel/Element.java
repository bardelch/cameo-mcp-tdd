package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

/** What the fake answers for every element. See fakecameo.FakeElement for the behaviour and its evidence. */
public interface Element extends com.nomagic.magicdraw.uml.BaseElement, org.eclipse.emf.ecore.EObject {
    String getID();

    Element getOwner();

    java.util.Collection<Element> getOwnedElement();

    org.eclipse.emf.ecore.EClass eClass();

    boolean isEditable();

    java.util.Collection<Relationship> get_relationshipOfRelatedElement();

    java.util.Collection<DirectedRelationship> get_directedRelationshipOfSource();

    java.util.Collection<DirectedRelationship> get_directedRelationshipOfTarget();
}

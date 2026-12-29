package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface Association extends Classifier, Relationship {
    java.util.List<Property> getMemberEnd();
}

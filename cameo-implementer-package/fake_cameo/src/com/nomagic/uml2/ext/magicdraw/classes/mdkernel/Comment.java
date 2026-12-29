package com.nomagic.uml2.ext.magicdraw.classes.mdkernel;

public interface Comment extends Element {
    java.util.Collection<Element> getAnnotatedElement();

    String getBody();

    void setBody(String body);
}

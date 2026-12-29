package com.nomagic.uml2.ext.magicdraw.mdprofiles;

public interface ProfileApplication extends com.nomagic.uml2.ext.magicdraw.classes.mdkernel.DirectedRelationship {
    Profile getAppliedProfile();

    void setAppliedProfile(Profile value);

    com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package getApplyingPackage();

    void setApplyingPackage(com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package value);
}

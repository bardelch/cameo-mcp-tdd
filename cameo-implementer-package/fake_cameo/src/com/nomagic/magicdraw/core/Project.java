package com.nomagic.magicdraw.core;

import com.nomagic.magicdraw.commands.CommandHistory;
import com.nomagic.magicdraw.uml.BaseElement;
import com.nomagic.magicdraw.uml.symbols.DiagramPresentationElement;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.impl.ElementsFactory;
import fakecameo.World;
import java.util.Collection;

/** The open project (P-PRJ-001, P-SES-002). */
public final class Project {
    private final String name;
    private final String fileName;
    private final CommandHistory history = new CommandHistory();
    private final ElementsFactory factory = new ElementsFactory();

    public Project(String name, String fileName) {
        this.name = name;
        this.fileName = fileName;
    }

    public String getName() {
        return name;
    }

    /** The absolute path of the .mdzip file, or null for a project that was never saved. */
    public String getFileName() {
        return fileName;
    }

    public com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Package getPrimaryModel() {
        return World.root();
    }

    /** Also finds what is drawn, so look before casting the result to Element (vendor's Javadoc). */
    public BaseElement getElementByID(String id) {
        return World.byId(id);
    }

    public ElementsFactory getElementsFactory() {
        return factory;
    }

    public CommandHistory getCommandHistory() {
        return history;
    }

    public Collection<DiagramPresentationElement> getDiagrams() {
        return World.diagrams();
    }

    public DiagramPresentationElement getDiagram(Diagram diagram) {
        return World.diagramOf(diagram);
    }

    /** The diagram in front, or null. */
    public DiagramPresentationElement getActiveDiagram() {
        return World.activeDiagram();
    }

    /** Are there unsaved changes? */
    public boolean isDirty() {
        return World.isDirty(this);
    }

    /** True for a project on a server, which is not saved but committed. */
    public boolean isRemote() {
        return World.isRemote(this);
    }
}

package com.nomagic.generictable;

import com.nomagic.magicdraw.core.Project;
import com.nomagic.magicdraw.openapi.uml.ReadOnlyElementException;
import com.nomagic.magicdraw.properties.Property;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Diagram;
import com.nomagic.uml2.ext.magicdraw.classes.mdkernel.Element;
import fakecameo.Tables;
import java.util.Collection;
import java.util.List;
import java.util.Map;

/** Generic tables (P-TAB-001 to -003). The state's {@code table_calls} lists what was called of it. */
public final class GenericTableManager {
    private GenericTableManager() {
    }

    /** Puts the table into the root model. Needs a session. */
    public static Diagram createGenericTable(Project project, String name) throws ReadOnlyElementException {
        return Tables.create(name);
    }

    public static void setTableElementTypes(Diagram table, List<Object> types) {
        Tables.setTypes(table, types);
    }

    public static void setScope(Diagram table, Collection<Element> scope) {
        Tables.setScope(table, scope);
    }

    /** Takes an ID that no column has, without a word. */
    public static void addColumnsById(Diagram table, List<String> columnIds) {
        Tables.addColumns(table, columnIds);
    }

    /** Builds the whole table, and whatever its columns hold is evaluated. */
    public static Map<Element, Map<String, Property>> getCellValues(Diagram table) {
        return Tables.cells(table);
    }

    /** As slow as all cells together (P-TAB-003), so the contract forbids it. */
    public static Property getCellValue(Diagram table, Element row, String columnId) {
        return Tables.oneCell();
    }
}

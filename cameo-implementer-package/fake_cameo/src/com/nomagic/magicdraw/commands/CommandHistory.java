package com.nomagic.magicdraw.commands;

import fakecameo.World;

/** One undo step for every closed session (P-SES-002, P-ELM-019). */
public class CommandHistory {
    public void undo() {
        World.undo();
    }
}

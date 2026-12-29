package com.nomagic.uml2.ext.magicdraw.commonbehaviors.mdcommunications;

public interface SignalEvent extends Event {
    Signal getSignal();

    void setSignal(Signal value);
}

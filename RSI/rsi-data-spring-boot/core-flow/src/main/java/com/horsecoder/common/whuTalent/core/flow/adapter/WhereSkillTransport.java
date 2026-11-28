package com.horsecoder.common.whuTalent.core.flow.adapter;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.horsecoder.common.whuTalent.core.service.where.WherePriorService;
import org.springframework.beans.factory.DisposableBean;
import org.springframework.stereotype.Component;

/** Lifecycle bridge for frozen static skill helpers; contains no inference logic. */
@Component
public final class WhereSkillTransport implements DisposableBean {
    private static volatile WhereSkillTransport active;
    private final WherePriorService service;

    public WhereSkillTransport(WherePriorService service) { this.service = service; active = this; }

    public static ObjectNode post(ObjectNode input) {
        WhereSkillTransport transport = active;
        if (transport == null) throw new IllegalStateException("Scaffold WHERE integration is not initialized");
        return transport.service.skill(input);
    }

    @Override public void destroy() { if (active == this) active = null; }
}

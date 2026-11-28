package com.horsecoder.common.whuTalent.core.flow.adapter;

import cc.eamon.open.flow.core.FlowEngine;
import cc.eamon.open.flow.core.stereotype.Flow;
import cc.eamon.open.flow.spring.FlowComponent;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.horsecoder.common.whuTalent.core.service.where.WherePriorService;

/** Registers the frozen knowledge-only experiment arm in the scaffold engine. */
@FlowComponent
public class WherePriorParseFlow {
    private final WherePriorService service;
    private final ObjectMapper json = new ObjectMapper();
    public WherePriorParseFlow(WherePriorService service) { this.service = service; }

    @Flow("WHERE_PRIOR_PARSE")
    public void run(String request) throws Exception {
        FlowEngine.instance().register("result", json.writeValueAsString(service.parse(json.readTree(request)).getBody()));
    }
}

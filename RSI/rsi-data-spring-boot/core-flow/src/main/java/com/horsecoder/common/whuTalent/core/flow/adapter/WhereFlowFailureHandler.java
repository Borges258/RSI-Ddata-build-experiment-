package com.horsecoder.common.whuTalent.core.flow.adapter;

import cc.eamon.open.flow.config.constants.FlowConstants;
import cc.eamon.open.flow.core.FlowEngine;
import com.horsecoder.common.whuTalent.core.flow.Skill.Where.WhereRequestMerge;
import com.horsecoder.common.whuTalent.core.flow.execution.FlowFailureHandler;
import java.util.Collections;
import java.util.Map;
import org.springframework.stereotype.Component;

@Component
public class WhereFlowFailureHandler implements FlowFailureHandler {
    @Override public boolean supports(String flowId) { return WhereRequestMerge.FLOW_ID.equals(flowId); }

    @Override public Map<String, Object> recover(Exception error, FlowEngine engine) {
        Object request = engine.retrieve(WhereRequestMerge.FLOW_ID, "request");
        if (request == null) request = engine.retrieve(FlowConstants.SCOPE_DEFAULT, "request");
        return Collections.<String, Object>singletonMap("result", WhereRequestMerge.flowFailure(error, request));
    }
}

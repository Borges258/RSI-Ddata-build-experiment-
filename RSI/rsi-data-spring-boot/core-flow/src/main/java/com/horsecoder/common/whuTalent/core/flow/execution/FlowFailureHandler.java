package com.horsecoder.common.whuTalent.core.flow.execution;

import cc.eamon.open.flow.core.FlowEngine;
import java.util.Map;

/** Flow-specific error contracts do not belong in the common HTTP/Feign entrance. */
public interface FlowFailureHandler {
    boolean supports(String flowId);
    Map<String, Object> recover(Exception error, FlowEngine engine);
}

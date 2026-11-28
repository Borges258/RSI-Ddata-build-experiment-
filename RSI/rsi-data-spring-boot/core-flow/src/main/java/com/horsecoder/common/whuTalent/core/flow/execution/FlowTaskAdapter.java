package com.horsecoder.common.whuTalent.core.flow.execution;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.Map;

/** Adapts a canvas task to a registered flow's declared inputs. */
public interface FlowTaskAdapter {
    boolean supports(String flowId);
    Map<String, Object> adapt(JsonNode view, Map<String, Object> params) throws Exception;
}

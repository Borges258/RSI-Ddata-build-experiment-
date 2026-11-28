package com.horsecoder.common.whuTalent.core.flow;

import cc.eamon.open.flow.core.FlowEngine;
import cc.eamon.open.flow.core.stereotype.support.route.ExecutorHolder;
import cc.eamon.open.flow.remote.FlowRequest;
import java.util.Map;
import org.springframework.stereotype.Service;
import com.horsecoder.common.whuTalent.core.flow.execution.FlowInvocation;

/**
 * Author: horsecoder
 * Email: eamon@horsecoder.com
 */
@Service
public class FlowEngineService {
  private final FlowInvocation invocation;

  public FlowEngineService(FlowInvocation invocation) {
    this.invocation = invocation;
  }

  public Map<String, Object> runFlowByFlowId(FlowRequest request) throws Exception {
    if (request == null) throw new IllegalArgumentException("Flow request is required");
    try {
      return invocation.invoke(request.getFlowId(), request.getParams());
    } finally {
      // A failed child may leave its routing stack in the thread-local executor.
      ExecutorHolder.clear();
      FlowEngine.instance().release();
    }
  }
}

package com.horsecoder.common.whuTalent.core.flow.execution;

import cc.eamon.open.flow.config.constants.FlowConstants;
import cc.eamon.open.flow.core.FlowEngine;
import cc.eamon.open.flow.core.stereotype.support.route.ExecutorHolder;
import cc.eamon.open.flow.route.Routes;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;

/** Shared registered-flow invocation for HTTP, Feign and canvas dispatch. */
@Service
public class FlowInvocation {
    private final List<FlowFailureHandler> failureHandlers;

    public FlowInvocation(List<FlowFailureHandler> failureHandlers) { this.failureHandlers = failureHandlers; }

    public Map<String, Object> invoke(String flowId, Map<String, Object> params) throws Exception {
        if (flowId == null || flowId.trim().isEmpty()) throw new IllegalArgumentException("flowId is required");
        FlowEngine engine = FlowEngine.instance();
        Routes parentRoutes = ExecutorHolder.get().getRoutes();
        try {
            if (params != null) params.forEach((key, value) -> engine.register(FlowConstants.SCOPE_DEFAULT, key, value));
            engine.run(flowId);
            return engine.retrieveFlowResults(flowId);
        } catch (Exception error) {
            for (FlowFailureHandler handler : failureHandlers)
                if (handler.supports(flowId)) return handler.recover(error, engine);
            throw error;
        } finally {
            // Flow 0.4.14 leaves child route frames after an exception. Restore the caller's frame.
            while (parentRoutes != null && ExecutorHolder.get().getRoutes() != parentRoutes) {
                Routes previous = ExecutorHolder.get().getRoutes();
                ExecutorHolder.recoverRoutes();
                if (ExecutorHolder.get().getRoutes() == previous)
                    throw new IllegalStateException("Flow route stack did not restore its caller");
            }
        }
    }
}

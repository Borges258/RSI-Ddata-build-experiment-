package com.horsecoder.common.whuTalent.core.flow.Run.code;

import cc.eamon.open.flow.core.FlowEngine;
import cc.eamon.open.flow.core.stereotype.Flow;
import cc.eamon.open.flow.spring.FlowComponent;
import com.horsecoder.common.whuTalent.core.flow.execution.FlowStructureRunner;

import java.lang.String;


/**
 * 运行
 * @com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN
 * <p>
 * Author: horsecoder
 * Email: eamon@horsecoder.com
 */
@FlowComponent
public class FlowCodeRun {
    private final FlowStructureRunner runner;

    public FlowCodeRun(FlowStructureRunner runner) {
        this.runner = runner;
    }

    /**
     * 运行
     * FLOW_CODE_RUN
     *
     * @param structure 结构
     * @result result 结果
     */
    @Flow("FLOW_CODE_RUN")
    public void flowCodeRun(
            String structure
    ) throws Exception {
        String result = runner.run(structure);
        FlowEngine.instance().setFlowScope(FlowStructureRunner.FLOW_ID);
        FlowEngine.instance().register("result", result);

    }


}

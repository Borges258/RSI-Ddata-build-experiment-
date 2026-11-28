import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Button } from 'antd';
import styles from './index.module.css';
import type { LoginProps } from './types';

import VisualDiagram, { VisualToolbarConfig } from '@horsecoder/visual-core';


import {
  VisualCanvasConfig,
  VisualElementConfig,
  VisualLinkConfig,
} from '@horsecoder/visual-core';
import StandardModelEntityWrapper from '@/components/StandardModelEntity/wrapper';
import StandardModelLinkWrapper from '@/components/StandardModelLink/wrapper';
import { getView, refreshCanvasLocked, refreshElementLocked, setView } from './handler/handler/diagramHandler';

import { first_test } from './test/first_test';
import { wikisql_where_knowledge } from './test/wikisql_where_knowledge';
import WhereTenResults from './experiment/WhereTenResults';
import { requireBackend, runTen, snapshotKnowledge, type TenReport } from './experiment/whereTen';


/**
 * 组件布局: 登录
 */
const LoginPage: React.FC<LoginProps> = () => {



  // 内部数据: diagramRefInner(diagramRef)
  const diagramRef = useRef<any>(null);
  const runningRef = useRef(false);
  const [running, setRunning] = useState(false);
  const [resultOpen, setResultOpen] = useState(false);
  const [report, setReport] = useState<TenReport | null>(null);
  const [runError, setRunError] = useState('');

  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      if (runningRef.current) { event.preventDefault(); event.returnValue = ''; }
    };
    window.addEventListener('beforeunload', guard);
    return () => window.removeEventListener('beforeunload', guard);
  }, []);

  const runExperiment = async () => {
    if (runningRef.current) return;
    runningRef.current = true;
    setRunning(true); setRunError(''); setReport(null); setResultOpen(true);
    try {
      const canvas = snapshotKnowledge(getView(diagramRef));
      await requireBackend();
      await runTen(canvas, setReport);
    } catch (error) {
      setRunError(error instanceof Error ? error.message : '实验未能启动，请检查前后端服务。');
    } finally {
      runningRef.current = false; setRunning(false);
    }
  };
  // 内部数据: 工具栏配置(toolbarConfig)
  const toolbarConfig: VisualToolbarConfig = useMemo(() => [], []);

  useEffect(() => {
    if (diagramRef.current) {
      refreshCanvasLocked(diagramRef, false);
      setView(diagramRef, wikisql_where_knowledge);
    };
  }, [])




  const elementConfig: VisualElementConfig = useMemo(
    () => ({
      components: {
        model: {
          component: StandardModelEntityWrapper,
          minSize: {
            width: 100,
            height: 55,
          },
        },
      },
    }),
    [],
  );

  const linkConfig: VisualLinkConfig = useMemo(
    () => ({
      components: {
        relation: {
          component: StandardModelLinkWrapper,
          hasArrow: true,
          showName: true,
        },
      },
    }),
    [],
  );

    const canvasConfig: VisualCanvasConfig = useMemo(
    () => ({
      toolbarConfig,
      elementConfig,
      linkConfig,
      globalConfig: {
        gridSize: 25,
      },
    }),
    [toolbarConfig, elementConfig, linkConfig],
  );


  return (
    <>
      <div
        className={styles.div}
      >
        <Button
          className={styles.divButton0}
          type="primary"
          aria-label="运行"
          loading={running}
          onClick={runExperiment}
        >
          {`运行`}
        </Button>
      </div>
      <VisualDiagram
        // className={styles.divDiv0}
        ref={diagramRef}
        // {...props.actions.eventsDiv}
        canvasConfig={canvasConfig}
      />
      <WhereTenResults open={resultOpen} running={running} report={report} error={runError} onClose={() => setResultOpen(false)} />
    </>
  );
};

export default LoginPage;

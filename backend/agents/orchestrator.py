"""
Orchestrator Agent — coordinates the full analysis pipeline.

This is a CODE-DRIVEN orchestrator (not LLM-driven).
It runs Python compute first, then invokes each AI agent in sequence,
passing outputs forward. Handles partial failures gracefully.
"""

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from backend.services.quality_analyzer import analyze_quality
from backend.services.statistical_analyzer import analyze_statistics
from backend.services.chart_generator import generate_all_charts
from backend.services.ml_analyzer import analyze_ml
from backend.services.file_service import load_dataset
from backend.agents.data_quality_agent import DataQualityAgent
from backend.agents.eda_agent import EDAAgent
from backend.agents.visualization_agent import VisualizationAgent
from backend.agents.ml_agent import MLAgent
from backend.agents.business_insight_agent import BusinessInsightAgent
from backend.agents.report_agent import ReportAgent
from backend.database.models import update_analysis_status, update_analysis_results

logger = logging.getLogger(__name__)


class Orchestrator:
    """
    Central coordinator for the multi-agent analysis pipeline.

    Pipeline:
    1. Python Compute → quality, statistics, charts, ML analysis
    2. AI Agents → quality insights, EDA insights, viz insights, ML insights
    3. Synthesis → business insights, final report
    """

    def __init__(self):
        self.data_quality_agent = DataQualityAgent()
        self.eda_agent = EDAAgent()
        self.viz_agent = VisualizationAgent()
        self.ml_agent = MLAgent()
        self.business_agent = BusinessInsightAgent()
        self.report_agent = ReportAgent()

    async def run_analysis(self, analysis_id: str, file_path: str, filename: str) -> Dict[str, Any]:
        """
        Execute the complete analysis pipeline.

        Returns a dict with all results and status.
        """
        start_time = time.time()
        context: Dict[str, Any] = {"filename": filename}
        errors: list = []

        try:
            await update_analysis_status(analysis_id, "processing")

            # ════════════════════════════════════════════════════════
            # PHASE 1: Python Compute Layer (deterministic)
            # ════════════════════════════════════════════════════════
            logger.info("[%s] Phase 1: Python compute layer", analysis_id)

            df = load_dataset(Path(file_path))

            # 1a. Quality Analysis
            quality_result = analyze_quality(df)
            quality_dict = quality_result.model_dump()
            context["quality_result"] = quality_dict
            await update_analysis_results(analysis_id, "quality_result", quality_dict)

            # 1b. Statistical Analysis
            eda_result = analyze_statistics(df)
            eda_dict = eda_result.model_dump()
            context["eda_result"] = eda_dict
            await update_analysis_results(analysis_id, "eda_result", eda_dict)

            # 1c. Chart Generation
            charts = generate_all_charts(df, quality_dict, eda_dict)
            charts_dict = [c.model_dump() for c in charts]
            context["charts_result"] = charts_dict
            await update_analysis_results(analysis_id, "charts_result", charts_dict)
            

            # 1d. ML Analysis
            ml_result = analyze_ml(df)
            ml_dict = ml_result.model_dump()
            context["ml_result"] = ml_dict
            await update_analysis_results(analysis_id, "ml_result", ml_dict)

            logger.info("[%s] Phase 1 complete: computed quality, EDA, charts, ML", analysis_id)

            # ════════════════════════════════════════════════════════
            # PHASE 2: AI Agent Layer (LLM reasoning)
            # ════════════════════════════════════════════════════════
            logger.info("[%s] Phase 2: AI agent layer", analysis_id)

            # 2a. Data Quality Agent
            quality_output = await self._run_agent(
                self.data_quality_agent, context, analysis_id, "quality_insights", errors
            )
            if quality_output:
                context["quality_insights"] = quality_output

            # 2b. EDA Agent
            eda_output = await self._run_agent(
                self.eda_agent, context, analysis_id, "eda_insights", errors
            )
            if eda_output:
                context["eda_insights"] = eda_output

            # 2c. Visualization Agent
            viz_output = await self._run_agent(
                self.viz_agent, context, analysis_id, "viz_insights", errors
            )
            if viz_output:
                context["viz_insights"] = viz_output

            # 2d. ML Agent
            ml_output = await self._run_agent(
                self.ml_agent, context, analysis_id, "ml_insights", errors
            )
            if ml_output:
                context["ml_insights"] = ml_output

            logger.info("[%s] Phase 2 complete: 4 AI agents processed", analysis_id)

            # ════════════════════════════════════════════════════════
            # PHASE 3: Synthesis (Business Insights + Report)
            # ════════════════════════════════════════════════════════
            logger.info("[%s] Phase 3: Synthesis layer", analysis_id)

            # 3a. Business Insight Agent
            biz_output = await self._run_agent(
                self.business_agent, context, analysis_id, "business_insights", errors
            )
            if biz_output:
                context["business_insights"] = biz_output

            # 3b. Report Agent
            report_output = await self._run_agent(
                self.report_agent, context, analysis_id, "report", errors
            )
            if report_output:
                context["report"] = report_output

            # ════════════════════════════════════════════════════════
            # DONE
            # ════════════════════════════════════════════════════════
            elapsed = time.time() - start_time
            status = "completed" if not errors else "completed_with_warnings"

            await update_analysis_status(
                analysis_id, status,
                error_message=json.dumps(errors) if errors else None,
            )

            logger.info(
                "[%s] Analysis complete in %.1fs (status=%s, errors=%d)",
                analysis_id, elapsed, status, len(errors),
            )

            return {
                "status": status,
                "elapsed_seconds": round(elapsed, 1),
                "errors": errors,
            }

        except Exception as e:
            logger.error("[%s] Analysis failed: %s", analysis_id, e, exc_info=True)
            await update_analysis_status(analysis_id, "failed", error_message=str(e))
            return {
                "status": "failed",
                "errors": [str(e)],
            }

    async def _run_agent(
        self,
        agent,
        context: Dict[str, Any],
        analysis_id: str,
        result_field: str,
        errors: list,
    ) -> Any:
        """Run a single agent with error isolation."""
        try:
            logger.info("[%s] Running %s...", analysis_id, agent.agent_name)
            output = await agent.execute(context)

            if output.success:
                await update_analysis_results(analysis_id, result_field, output.data)
                logger.info("[%s] %s completed successfully", analysis_id, agent.agent_name)
                return output.data
            else:
                error_msg = f"{agent.agent_name} failed: {output.error}"
                errors.append(error_msg)
                logger.warning("[%s] %s", analysis_id, error_msg)
                return None

        except Exception as e:
            error_msg = f"{agent.agent_name} exception: {str(e)}"
            errors.append(error_msg)
            logger.error("[%s] %s", analysis_id, error_msg, exc_info=True)
            return None

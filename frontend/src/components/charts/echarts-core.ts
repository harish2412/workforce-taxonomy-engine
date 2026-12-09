/** Modular ECharts build: only the chart types this app uses (keeps the client bundle small). */
import * as echarts from "echarts/core";
import { BarChart, GraphChart, HeatmapChart, LineChart, SankeyChart, ScatterChart, TreemapChart, SunburstChart } from "echarts/charts";
import {
  AriaComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
  DatasetComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";

echarts.use([
  BarChart, GraphChart, HeatmapChart, LineChart, SankeyChart, ScatterChart, TreemapChart, SunburstChart,
  AriaComponent, DataZoomComponent, GridComponent, LegendComponent, MarkLineComponent, TooltipComponent, VisualMapComponent, DatasetComponent,
  CanvasRenderer,
]);
export default echarts;

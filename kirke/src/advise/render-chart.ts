import { z } from 'zod';
import { dataTool } from '../shared/tools/data-tool';

// Returns a chart spec, never drawing code. Whatever displays the chat renders the spec.
export const renderChart = dataTool({
  id: 'render_chart',
  description: 'Builds a chart spec from figures your analysts already reported. Use it only when a chart makes the answer clearer, and never with invented data.',
  source: 'Kirke',
  inputSchema: z.object({
    type: z.enum(['line', 'bar', 'scatter', 'pie']),
    title: z.string().min(1),
    xLabel: z.string().optional(),
    yLabel: z.string().optional(),
    series: z
      .array(
        z.object({
          name: z.string().min(1),
          points: z.array(z.object({ x: z.union([z.string(), z.number()]), y: z.number() })).min(1),
        }),
      )
      .min(1),
    dataSource: z.string().min(1).describe('Where the figures came from'),
  }),
  run: async (spec) => spec,
});

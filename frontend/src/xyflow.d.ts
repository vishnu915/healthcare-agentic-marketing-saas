declare module '@xyflow/react' {
  import type { ComponentType, ReactElement } from 'react'
  export type Edge = { id: string; source: string; target: string; animated?: boolean }
  export type Node<T = Record<string, unknown>> = { id: string; type?: string; position: { x: number; y: number }; data: T }
  export type NodeProps<T = any> = { data: T }
  export const Background: ComponentType<any>
  export const Controls: ComponentType<any>
  export const Handle: ComponentType<any>
  export const MiniMap: ComponentType<any>
  export const Position: { Left: any; Right: any; Top: any; Bottom: any }
  export const ReactFlow: ComponentType<any>
}

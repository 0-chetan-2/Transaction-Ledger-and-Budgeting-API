import type { ReactNode } from "react";

export {
    Bar,
    CartesianGrid,
    Cell,
    Legend,
    Pie,
    PieChart,
    ResponsiveContainer,
    XAxis,
} from "./recharts";

type ChartPoint = Record<string, string | number>;

export function BarChart({ data, children }: { data: ChartPoint[]; children?: ReactNode }) {
    return (
        <div role="img" aria-label="Monthly income and expenses chart">
            {data.map((point, index) => (
                <p key={`${point.monthName ?? point.month}-${index}`}>
                    {point.monthName ?? point.month}: Income {point.income}; Expenses {point.expenses}
                </p>
            ))}
            {children}
        </div>
    );
}

export function Tooltip({ formatter }: { formatter?: (value: number) => ReactNode }) {
    return (
        <span aria-label="Chart tooltip amount">
            {formatter?.(99.99)}
        </span>
    );
}

export function YAxis({ tickFormatter }: { tickFormatter?: (value: number) => ReactNode }) {
    return (
        <span aria-label="Chart axis amount">
            {tickFormatter?.(1250.5)}
        </span>
    );
}

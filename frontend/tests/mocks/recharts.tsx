import type { ReactNode } from "react";

type ChartPoint = Record<string, string | number>;

export function ResponsiveContainer({ children }: { children: ReactNode }) {
    return <div>{children}</div>;
}

export function BarChart({ data }: { data: ChartPoint[] }) {
    return (
        <div role="img" aria-label="Monthly income and expenses chart">
            {data.map((point, index) => (
                <p key={`${point.monthName ?? point.month}-${index}`}>
                    {point.monthName ?? point.month}: Income {point.income}; Expenses {point.expenses}
                </p>
            ))}
        </div>
    );
}

export function PieChart({ children }: { children: ReactNode }) {
    return <div role="img" aria-label="Category spending chart">{children}</div>;
}

export function Pie({ data }: { data: ChartPoint[] }) {
    return (
        <div>
            {data.map((point, index) => (
                <p key={`${point.name}-${index}`}>{point.name}: {point.value}</p>
            ))}
        </div>
    );
}

export function Bar() { return null; }
export function CartesianGrid() { return null; }
export function Cell() { return null; }
export function Legend() { return null; }
export function Tooltip() { return null; }
export function XAxis() { return null; }
export function YAxis() { return null; }

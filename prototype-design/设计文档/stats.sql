-- 设计示例。:month 为 YYYY-MM；时间存 UTC，按北京时间归月。
-- 1. 月度完成率。空月返回 NULL，由界面显示“暂无数据”。
SELECT COUNT(*) AS total,
       COUNT(CASE WHEN status='已完成' THEN 1 END) AS completed,
       ROUND(100.0*COUNT(CASE WHEN status='已完成' THEN 1 END)/NULLIF(COUNT(*),0),1) AS completion_pct
FROM tasks WHERE strftime('%Y-%m',due_at,'+8 hours')=:month;

-- 2. 分类占比，分母与完成率一致。
WITH monthly AS (
 SELECT kind FROM tasks WHERE strftime('%Y-%m',due_at,'+8 hours')=:month
)
SELECT kind,COUNT(*) AS n,ROUND(100.0*COUNT(*)/(SELECT COUNT(*) FROM monthly),1) AS pct
FROM monthly GROUP BY kind ORDER BY n DESC, kind;

-- 3. 截至所选月的六个月趋势；空月显示零。
WITH RECURSIVE months(m) AS (
 SELECT date(:month || '-01','-5 months') UNION ALL
 SELECT date(m,'+1 month') FROM months WHERE m < date(:month || '-01')
)
SELECT strftime('%Y-%m',m) AS month,COUNT(t.id) AS task_count
FROM months LEFT JOIN tasks t ON strftime('%Y-%m',t.due_at,'+8 hours')=strftime('%Y-%m',m)
GROUP BY m ORDER BY m;


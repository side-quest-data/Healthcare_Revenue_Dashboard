USE PortfolioRCM;
GO
-- 1. Executive KPI view: all measures respect snapshot semantics.
CREATE OR ALTER VIEW dbo.vw_RcmKPI AS
SELECT COUNT(*) AS Claims, SUM(BilledAmount) AS Billed, SUM(AllowedAmount) AS Allowed,
 SUM(ContractualAdjustment) AS ContractualAdjustment, SUM(PaidAmount) AS Paid,
 SUM(WriteOffAmount) AS WriteOff, SUM(OutstandingAmount) AS OutstandingAR,
 SUM(CASE WHEN PayerID<>5 THEN 1 ELSE 0 END) AS InsuredClaims,
 SUM(CASE WHEN PayerID<>5 THEN InitiallyDenied ELSE 0 END) AS InitialDenials,
 1.0*SUM(CASE WHEN PayerID<>5 THEN InitiallyDenied ELSE 0 END)/
 NULLIF(SUM(CASE WHEN PayerID<>5 THEN 1 ELSE 0 END),0) AS InitialDenialRate,
 SUM(PaidAmount)/NULLIF(SUM(AllowedAmount),0) AS CollectionRealization,
 SUM(CASE WHEN AgeDays>90 THEN OutstandingAmount ELSE 0 END) AS AROver90,
 SUM(CASE WHEN AgeDays>90 THEN OutstandingAmount ELSE 0 END)/NULLIF(SUM(OutstandingAmount),0) AS AROver90Share
FROM dbo.FactClaims;
GO
SELECT * FROM dbo.vw_RcmKPI;
-- 2. Payer comparison, using only insurance claims.
SELECT p.PayerName, COUNT(*) Claims, SUM(f.InitiallyDenied) InitialDenials,
 1.0*SUM(f.InitiallyDenied)/NULLIF(COUNT(*),0) InitialDenialRate,
 SUM(f.OutstandingAmount) OutstandingAR
FROM dbo.FactClaims f JOIN dbo.DimPayer p ON p.PayerID=f.PayerID
WHERE f.PayerID<>5 GROUP BY p.PayerName ORDER BY InitialDenialRate DESC;
-- 3. Receivables aging. This is a single fixed snapshot, NOT a historical AR series.
SELECT AgingBucket, SUM(OutstandingAmount) OutstandingAR
FROM dbo.FactClaims WHERE OutstandingAmount>0 GROUP BY AgingBucket
ORDER BY CASE AgingBucket WHEN '0-30' THEN 1 WHEN '31-60' THEN 2 WHEN '61-90' THEN 3 WHEN '91-120' THEN 4 ELSE 5 END;
-- 4. Submission cohorts, month-over-month volume and 3-month rolling weighted denial rate.
WITH monthly AS (
 SELECT d.MonthStart, COUNT(*) Claims, SUM(f.BilledAmount) Billed,
 SUM(f.AllowedAmount) Allowed, SUM(f.PaidAmount) Paid,
 SUM(CASE WHEN f.PayerID<>5 THEN 1 ELSE 0 END) Insured,
 SUM(CASE WHEN f.PayerID<>5 THEN f.InitiallyDenied ELSE 0 END) Denials
 FROM dbo.FactClaims f JOIN dbo.DimDate d ON f.SubmissionDate=d.[Date]
 GROUP BY d.MonthStart
)
SELECT *, LAG(Claims) OVER(ORDER BY MonthStart) PriorMonthClaims,
 1.0*(Claims-LAG(Claims) OVER(ORDER BY MonthStart))/
 NULLIF(LAG(Claims) OVER(ORDER BY MonthStart),0) MoMClaimGrowth,
 1.0*SUM(Denials) OVER(ORDER BY MonthStart ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)/
 NULLIF(SUM(Insured) OVER(ORDER BY MonthStart ROWS BETWEEN 2 PRECEDING AND CURRENT ROW),0) Rolling3MonthDenialRate
FROM monthly ORDER BY MonthStart;
-- 5. Prioritize payer and department combinations by aged AR.
WITH ranked AS (
 SELECT p.PayerName,d.DepartmentName,SUM(f.OutstandingAmount) AROver90
 FROM dbo.FactClaims f JOIN dbo.DimPayer p ON f.PayerID=p.PayerID
 JOIN dbo.DimDepartment d ON f.DepartmentID=d.DepartmentID
 WHERE f.AgeDays>90 AND f.OutstandingAmount>0
 GROUP BY p.PayerName,d.DepartmentName
)
SELECT *, DENSE_RANK() OVER(ORDER BY AROver90 DESC) PriorityRank
FROM ranked ORDER BY PriorityRank;
-- 6. Initial denial root causes by dollar exposure (not denied-dollar amount).
SELECT d.DenialReason, COUNT(*) InitiallyDeniedClaims, SUM(f.OutstandingAmount) RemainingAR
FROM dbo.FactClaims f JOIN dbo.DimDenial d ON f.DenialReasonID=d.DenialReasonID
WHERE f.InitiallyDenied=1 GROUP BY d.DenialReason ORDER BY RemainingAR DESC;
-- Validation: zero rows expected.
SELECT * FROM dbo.FactClaims
WHERE BilledAmount<>AllowedAmount+ContractualAdjustment
 OR AllowedAmount<>PaidAmount+WriteOffAmount+OutstandingAmount
 OR AgeDays<>DATEDIFF(day,SubmissionDate,SnapshotDate)
 OR (InitiallyDenied=1 AND DenialReasonID=0)
 OR (InitiallyDenied=0 AND DenialReasonID<>0)
 OR (PayerID=5 AND InitiallyDenied=1)
 OR (ClaimStatus='Open' AND OutstandingAmount<=0)
 OR (ClaimStatus<>'Open' AND OutstandingAmount<>0)
 OR BilledAmount<0 OR AllowedAmount<0 OR PaidAmount<0 OR WriteOffAmount<0 OR OutstandingAmount<0 OR ContractualAdjustment<0;

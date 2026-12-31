-- Enable Query > SQLCMD Mode in SSMS, then replace this path.
-- Files must be on a location readable by the SQL Server service account.
-- Run once after 01_schema.sql. Rerun schema to start over.
:setvar DataDir "C:\Portfolio\day01_rcm\data"
USE PortfolioRCM;
GO
SET XACT_ABORT ON;
BEGIN TRANSACTION;
BULK INSERT dbo.DimPayer FROM '$(DataDir)\dim_payer.csv' WITH(FIRSTROW=2,FIELDTERMINATOR=',',ROWTERMINATOR='0x0a',TABLOCK, CHECK_CONSTRAINTS);
BULK INSERT dbo.DimDepartment FROM '$(DataDir)\dim_department.csv' WITH(FIRSTROW=2,FIELDTERMINATOR=',',ROWTERMINATOR='0x0a',TABLOCK, CHECK_CONSTRAINTS);
BULK INSERT dbo.DimDenial FROM '$(DataDir)\dim_denial.csv' WITH(FIRSTROW=2,FIELDTERMINATOR=',',ROWTERMINATOR='0x0a',TABLOCK, CHECK_CONSTRAINTS);
BULK INSERT dbo.DimDate FROM '$(DataDir)\dim_date.csv' WITH(FIRSTROW=2,FIELDTERMINATOR=',',ROWTERMINATOR='0x0a',TABLOCK, CHECK_CONSTRAINTS);
BULK INSERT dbo.FactClaims FROM '$(DataDir)\fact_claims.csv' WITH(FIRSTROW=2,FIELDTERMINATOR=',',ROWTERMINATOR='0x0a',TABLOCK, CHECK_CONSTRAINTS);
IF (SELECT COUNT(*) FROM dbo.FactClaims) <> 20000
    THROW 50001, 'Unexpected claim count; reload data.', 1;
COMMIT;
GO
CREATE INDEX IX_FactClaims_Submission ON dbo.FactClaims(SubmissionDate, PayerID) INCLUDE(InitiallyDenied, AllowedAmount,PaidAmount,OutstandingAmount);

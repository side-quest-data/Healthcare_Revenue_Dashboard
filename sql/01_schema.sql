-- SQL Server. Run in SSMS against your local portfolio server.
IF DB_ID('PortfolioRCM') IS NULL EXEC('CREATE DATABASE PortfolioRCM');
GO
USE PortfolioRCM;
GO
DROP TABLE IF EXISTS dbo.FactClaims;
DROP TABLE IF EXISTS dbo.DimPayer;
DROP TABLE IF EXISTS dbo.DimDepartment;
DROP TABLE IF EXISTS dbo.DimDenial;
DROP TABLE IF EXISTS dbo.DimDate;
GO
CREATE TABLE dbo.DimPayer(PayerID int PRIMARY KEY, PayerName varchar(50) NOT NULL);
CREATE TABLE dbo.DimDepartment(DepartmentID int PRIMARY KEY, DepartmentName varchar(50) NOT NULL);
CREATE TABLE dbo.DimDenial(DenialReasonID int PRIMARY KEY, DenialReason varchar(50) NOT NULL);
CREATE TABLE dbo.DimDate([Date] date PRIMARY KEY, [Year] int NOT NULL, MonthNumber int NOT NULL, YearMonth char(7) NOT NULL, MonthStart date NOT NULL);
CREATE TABLE dbo.FactClaims(
 ClaimID int PRIMARY KEY,
 ServiceDate date NOT NULL, SubmissionDate date NOT NULL REFERENCES dbo.DimDate([Date]),
 SnapshotDate date NOT NULL,
 PayerID int NOT NULL REFERENCES dbo.DimPayer(PayerID),
 DepartmentID int NOT NULL REFERENCES dbo.DimDepartment(DepartmentID),
 DenialReasonID int NOT NULL REFERENCES dbo.DimDenial(DenialReasonID),
 InitiallyDenied int NOT NULL CHECK(InitiallyDenied IN (0,1)),
 ClaimStatus varchar(30) NOT NULL, AgeDays int NOT NULL CHECK(AgeDays>=0),
 AgingBucket varchar(10) NOT NULL,
 BilledAmount decimal(15,2) NOT NULL, AllowedAmount decimal(15,2) NOT NULL,
 ContractualAdjustment decimal(15,2) NOT NULL, PaidAmount decimal(15,2) NOT NULL,
 WriteOffAmount decimal(15,2) NOT NULL, OutstandingAmount decimal(15,2) NOT NULL,
 CHECK(ServiceDate<=SubmissionDate AND SubmissionDate<=SnapshotDate),
 CHECK(BilledAmount=AllowedAmount+ContractualAdjustment),
 CHECK(AllowedAmount=PaidAmount+WriteOffAmount+OutstandingAmount)
);

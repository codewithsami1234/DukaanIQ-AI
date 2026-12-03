# Retired. Reading or running this file does not deploy anything.
# It does not call AWS, Docker, Vercel, Git, or the database migration command.
#
# The live API is already on Vercel Hobby:
#   https://dukaaniq-api-live.vercel.app
# The live frontend is:
#   https://dukaandiq-web.vercel.app
# The database is the existing Neon branch.
#
# This file used to build a container and push it to Amazon ECR for App Runner.
# That path is not the production deployment. AWS and Render are not used.
#Requires -Version 5.1
$ErrorActionPreference = "Stop"

Write-Host "DukaanIQ API hosting is Vercel, not AWS or Render."
Write-Host "No image was built. Nothing was pushed. No migration ran. No Git command ran."
Write-Host "Live API: https://dukaaniq-api-live.vercel.app"
Write-Host "See docs\deployment.md."
exit 0

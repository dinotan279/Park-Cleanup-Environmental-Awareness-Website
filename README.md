# Park Cleanup & Environmental Awareness Website

A university assignment project focused on using technology to record
park cleanup activities, monitor environmental cleanliness, visualize
project progress, and promote environmental awareness.

> **Project status:** Planning stage. The final design, technology
> stack, database structure, and feature scope have not yet been
> confirmed.

## 1. Project Overview

The project combines real-world park cleanup activities with a website
that records environmental data collected during each visit.

The intended workflow is:

**Cleanup Activity → Record Data → Store Data → Analyze Data → Visualize
Progress → Raise Awareness**

The website will help the team track cleanup activities over time and
communicate environmental information to visitors.

## 2. Project Objectives

-   Record data from park cleanup sessions.
-   Track rubbish quantity, weight, categories, and location.
-   Monitor cleanliness conditions over time.
-   Generate statistics and charts from recorded data.
-   Share waste separation guidelines and practical environmental tips.
-   Document the team's activities and project contributions.

## 3. Proposed Website Pages

  -----------------------------------------------------------------------
  Page                                Purpose
  ----------------------------------- -----------------------------------
  Dashboard / Homepage                Present an overview of the project,
                                      key statistics, recent cleanup
                                      activities, and progress.

  Cleanup Records                     Allow authorized team members to
                                      add, view, edit, and delete cleanup
                                      records.

  Statistics & Progress               Display charts and summaries based
                                      on stored cleanup data.

  Environmental Information           Share environmental facts and
                                      educational information.

  Waste Separation Guide /            Explain waste categories, disposal
  Environmental Tips                  guidance, recycling, and everyday
                                      environmental practices.

  About Us                            Introduce the project, its
                                      objectives, team members, and
                                      completed activities.
  -----------------------------------------------------------------------

These pages are proposed and may be adjusted after reviewing the
assignment requirements.

## 4. Proposed Core Features

### 4.1 Cleanup Record Management

Each cleanup session may contain:

  -----------------------------------------------------------------------
  Field                               Description
  ----------------------------------- -----------------------------------
  Cleanup date                        Date of the cleanup activity

  Location / area                     Park or specific area cleaned

  Number of volunteers                Number of participants

  Total waste weight                  Total rubbish collected, preferably
                                      recorded in kilograms

  Total waste items                   Number of rubbish items collected

  Plastic weight                      Weight of plastic waste

  Paper weight                        Weight of paper waste

  Metal weight                        Weight of metal waste

  Other waste weight                  Weight of other waste

  Cleanliness score                   Area cleanliness rating from 1 to
                                      10

  Weather                             Weather during the activity

  Environmental conditions            Relevant conditions such as wet or
                                      dry ground

  Notes                               Additional observations
  -----------------------------------------------------------------------

**Proposed record-management operations:** - Create a cleanup record. -
View cleanup records. - Update an existing record. - Delete a record.

### 4.2 Dashboard Statistics

The dashboard may display automatically calculated values such as:

-   Total cleanup sessions.
-   Total waste collected (kg).
-   Total waste items collected.
-   Total volunteers involved.
-   Average cleanliness score.

Statistics should be calculated from the stored records rather than
manually entered as separate totals.

### 4.3 Statistics & Data Visualization

Proposed charts include:

1.  **Waste Collected Over Time** --- compare the weight of rubbish
    collected across cleanup sessions.
2.  **Waste Category Breakdown** --- show the proportion or weight of
    plastic, paper, metal, and other waste.
3.  **Cleanliness Score Over Time** --- track changes in the recorded
    cleanliness score.
4.  **Cleanup Session Comparison** --- compare collected waste or other
    metrics between visits.
5.  **Area Comparison** --- optionally compare cleanliness and rubbish
    data across different park areas.

Interpretation note: A decrease in rubbish collected does not
automatically prove that an area has become cleaner. Results may also be
affected by cleanup duration, volunteer numbers, weather, location, and
the size of the area covered. Records should use consistent methods
where possible.

### 4.4 Environmental Education

Potential content includes:

-   Waste separation and recycling guidelines.
-   Examples of common waste categories.
-   Environmental facts.
-   The effects of littering and pollution.
-   Practical environmental tips.

This content may initially be static. A database-backed content
management feature can be considered later if needed.

### 4.5 About Us

The page may include:

-   Project background.
-   Project objectives.
-   Team member introductions and roles.
-   Cleanup activities completed.
-   Project achievements and impact statistics.

## 5. Proposed Feature Priorities

### Phase 1 --- Minimum Viable Product (MVP)

-   [ ] Dashboard / Homepage.
-   [ ] Add cleanup records.
-   [ ] View cleanup records.
-   [ ] Edit cleanup records.
-   [ ] Delete cleanup records.
-   [ ] Store cleanup data in a database.
-   [ ] Automatically calculate dashboard statistics.
-   [ ] Display at least 2--3 useful charts.
-   [ ] Environmental information and waste separation guide.
-   [ ] About Us page.

### Phase 2 --- Additional Features

-   [ ] Search cleanup records.
-   [ ] Filter records by date.
-   [ ] Filter records by park area.
-   [ ] Waste category statistics.
-   [ ] Cleanliness comparison between areas.
-   [ ] Upload cleanup photos.
-   [ ] Responsive layout improvements.
-   [ ] Admin dashboard or content management.

### Phase 3 --- Optional / Advanced Features

-   [ ] Interactive park map.
-   [ ] User login and role management.
-   [ ] Volunteer registration.
-   [ ] Public feedback.
-   [ ] Environmental article management.
-   [ ] Before-and-after photo comparison.

The team should complete and test the MVP before taking on optional
features.

## 6. Initial Database Proposal

The database design has not been finalized. The following is an initial
direction for discussion.

### CleanupRecord

Possible fields:

-   `record_id` --- Primary Key.
-   `date` --- Cleanup date.
-   `area` --- Park location or area.
-   `volunteers` --- Number of volunteers.
-   `total_weight` --- Total waste weight.
-   `total_items` --- Total number of waste items.
-   `plastic_weight` --- Plastic waste weight.
-   `paper_weight` --- Paper waste weight.
-   `metal_weight` --- Metal waste weight.
-   `other_weight` --- Other waste weight.
-   `cleanliness_score` --- Score from 1 to 10.
-   `weather` --- Weather condition.
-   `ground_condition` --- For example, dry or wet.
-   `notes` --- Additional observations.

### EnvironmentalContent (Optional)

This table is only needed if the team decides to manage educational
content through the website.

Possible fields:

-   `content_id` --- Primary Key.
-   `title` --- Content title.
-   `category` --- For example, tips, recycling, or environmental facts.
-   `description` --- Content body.
-   `image` --- Optional image reference.

The final schema should be reviewed for suitable data types,
relationships, primary keys, foreign keys, and normalization before
implementation.

## 7. Suggested Team Workstreams

The project is organized into four planning and development workstreams.

  -----------------------------------------------------------------------
  Workstream                          Main Responsibilities
  ----------------------------------- -----------------------------------
  Central Planning / Project          Assignment requirements, feature
  Information                         decisions, scope, progress
                                      tracking, and coordination.

  Frontend Development                UI/UX, page layouts, navigation,
                                      responsive design, and charts
                                      presentation.

  Backend Development                 Application logic, CRUD operations,
                                      validation, statistics
                                      calculations, and database
                                      integration.

  Database Design                     Tables, fields, data types, keys,
                                      relationships, ERD, and
                                      normalization.
  -----------------------------------------------------------------------

### Development Workflow

1.  Central Planning confirms the feature requirements.
2.  Database Design proposes and confirms the data structure.
3.  Backend Development implements the required logic and data
    operations.
4.  Frontend Development builds the pages and connects them to the
    backend.
5.  The team integrates, tests, and updates the project plan.

All workstreams should follow the same confirmed feature requirements to
avoid inconsistent implementations.

## 8. Design Direction

The proposed visual direction is a modern environmental theme.

Possible design characteristics:

-   Nature-inspired green and neutral colors.
-   Clear navigation and readable typography.
-   Simple dashboard cards for key statistics.
-   Charts that are easy to understand.
-   Consistent page layouts.
-   Responsive support for desktop, tablet, and mobile.

The exact color palette, typography, components, and page layouts are
still to be decided.

## 9. Technology Stack

**Not confirmed yet.**

The team should decide the frontend framework, backend framework,
database system, charting library, and deployment approach after
checking the assignment requirements and the team's skills.

Do not treat any particular technology as finalized until the team
confirms it.

## 10. Current Decisions and Open Questions

### Proposed Direction

-   The project will focus on park cleanup and environmental awareness.
-   Cleanup sessions will be recorded as structured data.
-   The website will use stored data to generate statistics and charts.
-   Environmental education content will be included.
-   The project will document team members and completed activities.
-   Development will be divided into planning, frontend, backend, and
    database workstreams.

### To Be Confirmed

-   [ ] Assignment requirements and marking rubric.
-   [ ] Final website name.
-   [ ] Target park and areas to be recorded.
-   [ ] Final list of website pages.
-   [ ] Final MVP feature list.
-   [ ] Cleanliness scoring method.
-   [ ] Waste measurement and recording method.
-   [ ] User roles and whether login is required.
-   [ ] Technology stack.
-   [ ] Database design and ERD.
-   [ ] Website design and color palette.
-   [ ] Hosting and deployment requirements.

## 11. Project Success Criteria

The project should aim to deliver a working website that:

-   Stores cleanup records reliably.
-   Supports the agreed record-management operations.
-   Calculates statistics from stored data.
-   Displays understandable charts based on actual records.
-   Provides useful environmental education content.
-   Clearly documents the team's project activities and contributions.

## 12. Project Summary

The main value of this project is the use of technology to turn cleanup
activities into structured environmental information.

**Our concept:**

> We use technology to collect environmental data, visualize cleanup
> progress, and promote environmental awareness.

**Core workflow:**

**Cleanup → Record → Store → Analyze → Visualize → Educate**

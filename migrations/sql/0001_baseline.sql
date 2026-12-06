-- Baseline: the EduTherapy schema as it existed when the API took ownership of it (December 2026).
-- Generated from the live database with pg_dump --schema-only. Do not edit; add new migrations instead.

CREATE TYPE public."AppointmentStatus" AS ENUM (
    'SCHEDULED',
    'COMPLETED',
    'CANCELLED',
    'NO_SHOW'
);

CREATE TYPE public."ChatRole" AS ENUM (
    'USER',
    'ASSISTANT'
);

CREATE TYPE public."Instrument" AS ENUM (
    'PHQ9',
    'GAD7'
);

CREATE TYPE public."ResourceType" AS ENUM (
    'ARTICLE',
    'VIDEO'
);

CREATE TYPE public."Role" AS ENUM (
    'STUDENT',
    'COUNSELLOR',
    'ADMIN'
);

CREATE TYPE public."SessionType" AS ENUM (
    'IN_PERSON',
    'VIDEO',
    'PHONE'
);

CREATE TABLE public."ActivityLog" (
    id text NOT NULL,
    "userId" text,
    action text NOT NULL,
    details text,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE public."Appointment" (
    id text NOT NULL,
    "studentId" text NOT NULL,
    "counsellorId" text NOT NULL,
    "startsAt" timestamp(3) without time zone NOT NULL,
    "endsAt" timestamp(3) without time zone NOT NULL,
    "sessionType" public."SessionType" NOT NULL,
    status public."AppointmentStatus" DEFAULT 'SCHEDULED'::public."AppointmentStatus" NOT NULL,
    reason text DEFAULT ''::text NOT NULL,
    "meetingLink" text,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "cancelledAt" timestamp(3) without time zone
);

CREATE TABLE public."Availability" (
    id text NOT NULL,
    "counsellorId" text NOT NULL,
    weekday integer NOT NULL,
    "startTime" text NOT NULL,
    "endTime" text NOT NULL
);

CREATE TABLE public."ChatMessage" (
    id text NOT NULL,
    "sessionId" text NOT NULL,
    role public."ChatRole" NOT NULL,
    content text NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE public."ChatSession" (
    id text NOT NULL,
    "userId" text NOT NULL,
    title text NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "updatedAt" timestamp(3) without time zone NOT NULL
);

CREATE TABLE public."Conversation" (
    id text NOT NULL,
    "studentId" text NOT NULL,
    "counsellorId" text NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "updatedAt" timestamp(3) without time zone NOT NULL
);

CREATE TABLE public."CounsellorProfile" (
    "userId" text NOT NULL,
    specialization text DEFAULT ''::text NOT NULL,
    bio text DEFAULT ''::text NOT NULL,
    "yearsExperience" integer DEFAULT 0 NOT NULL,
    "officeLocation" text DEFAULT ''::text NOT NULL,
    "offersInPerson" boolean DEFAULT true NOT NULL,
    "offersVideo" boolean DEFAULT true NOT NULL,
    "offersPhone" boolean DEFAULT true NOT NULL
);

CREATE TABLE public."Favourite" (
    "userId" text NOT NULL,
    "resourceId" text NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE public."Message" (
    id text NOT NULL,
    "conversationId" text NOT NULL,
    "senderId" text NOT NULL,
    body text NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "readAt" timestamp(3) without time zone
);

CREATE TABLE public."MoodEntry" (
    id text NOT NULL,
    "userId" text NOT NULL,
    day text NOT NULL,
    mood integer NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "updatedAt" timestamp(3) without time zone NOT NULL
);

CREATE TABLE public."Reply" (
    id text NOT NULL,
    "threadId" text NOT NULL,
    "authorId" text NOT NULL,
    body text NOT NULL,
    hidden boolean DEFAULT false NOT NULL,
    flagged boolean DEFAULT false NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE public."Report" (
    id text NOT NULL,
    "reporterId" text NOT NULL,
    "threadId" text,
    "replyId" text,
    reason text NOT NULL,
    resolved boolean DEFAULT false NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE public."Resource" (
    id text NOT NULL,
    slug text NOT NULL,
    title text NOT NULL,
    category text NOT NULL,
    summary text NOT NULL,
    body text NOT NULL,
    type public."ResourceType" DEFAULT 'ARTICLE'::public."ResourceType" NOT NULL,
    url text,
    "durationMinutes" integer DEFAULT 5 NOT NULL,
    published boolean DEFAULT true NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "updatedAt" timestamp(3) without time zone NOT NULL
);

CREATE TABLE public."ScreeningResult" (
    id text NOT NULL,
    "userId" text,
    instrument public."Instrument" NOT NULL,
    score integer NOT NULL,
    severity text NOT NULL,
    "riskFlag" boolean DEFAULT false NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE public."SessionNote" (
    id text NOT NULL,
    "appointmentId" text NOT NULL,
    "authorId" text NOT NULL,
    content text NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "editedAt" timestamp(3) without time zone
);

CREATE TABLE public."Thread" (
    id text NOT NULL,
    "authorId" text NOT NULL,
    topic text NOT NULL,
    title text NOT NULL,
    body text NOT NULL,
    hidden boolean DEFAULT false NOT NULL,
    flagged boolean DEFAULT false NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE public."ThreadLike" (
    "userId" text NOT NULL,
    "threadId" text NOT NULL
);

CREATE TABLE public."TimeOff" (
    id text NOT NULL,
    "counsellorId" text NOT NULL,
    day text NOT NULL,
    note text DEFAULT ''::text NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE TABLE public."User" (
    id text NOT NULL,
    email text NOT NULL,
    "passwordHash" text NOT NULL,
    "fullName" text NOT NULL,
    role public."Role" DEFAULT 'STUDENT'::public."Role" NOT NULL,
    "studentNumber" text,
    "isActive" boolean DEFAULT true NOT NULL,
    "createdAt" timestamp(3) without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "updatedAt" timestamp(3) without time zone NOT NULL,
    "importedAt" timestamp(3) without time zone,
    "mustChangePassword" boolean DEFAULT false NOT NULL,
    "passwordChangedAt" timestamp(3) without time zone
);

ALTER TABLE ONLY public."ActivityLog"
    ADD CONSTRAINT "ActivityLog_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."Appointment"
    ADD CONSTRAINT "Appointment_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."Availability"
    ADD CONSTRAINT "Availability_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."ChatMessage"
    ADD CONSTRAINT "ChatMessage_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."ChatSession"
    ADD CONSTRAINT "ChatSession_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."Conversation"
    ADD CONSTRAINT "Conversation_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."CounsellorProfile"
    ADD CONSTRAINT "CounsellorProfile_pkey" PRIMARY KEY ("userId");

ALTER TABLE ONLY public."Favourite"
    ADD CONSTRAINT "Favourite_pkey" PRIMARY KEY ("userId", "resourceId");

ALTER TABLE ONLY public."Message"
    ADD CONSTRAINT "Message_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."MoodEntry"
    ADD CONSTRAINT "MoodEntry_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."Reply"
    ADD CONSTRAINT "Reply_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."Report"
    ADD CONSTRAINT "Report_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."Resource"
    ADD CONSTRAINT "Resource_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."ScreeningResult"
    ADD CONSTRAINT "ScreeningResult_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."SessionNote"
    ADD CONSTRAINT "SessionNote_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."ThreadLike"
    ADD CONSTRAINT "ThreadLike_pkey" PRIMARY KEY ("userId", "threadId");

ALTER TABLE ONLY public."Thread"
    ADD CONSTRAINT "Thread_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."TimeOff"
    ADD CONSTRAINT "TimeOff_pkey" PRIMARY KEY (id);

ALTER TABLE ONLY public."User"
    ADD CONSTRAINT "User_pkey" PRIMARY KEY (id);

CREATE INDEX "ActivityLog_createdAt_idx" ON public."ActivityLog" USING btree ("createdAt");

CREATE INDEX "Appointment_counsellorId_startsAt_idx" ON public."Appointment" USING btree ("counsellorId", "startsAt");

CREATE INDEX "Appointment_studentId_startsAt_idx" ON public."Appointment" USING btree ("studentId", "startsAt");

CREATE UNIQUE INDEX "Availability_counsellorId_weekday_key" ON public."Availability" USING btree ("counsellorId", weekday);

CREATE UNIQUE INDEX "Conversation_studentId_counsellorId_key" ON public."Conversation" USING btree ("studentId", "counsellorId");

CREATE INDEX "Message_conversationId_createdAt_idx" ON public."Message" USING btree ("conversationId", "createdAt");

CREATE UNIQUE INDEX "MoodEntry_userId_day_key" ON public."MoodEntry" USING btree ("userId", day);

CREATE UNIQUE INDEX "Resource_slug_key" ON public."Resource" USING btree (slug);

CREATE INDEX "Thread_topic_createdAt_idx" ON public."Thread" USING btree (topic, "createdAt");

CREATE UNIQUE INDEX "TimeOff_counsellorId_day_key" ON public."TimeOff" USING btree ("counsellorId", day);

CREATE UNIQUE INDEX "User_email_key" ON public."User" USING btree (email);

CREATE INDEX "User_studentNumber_idx" ON public."User" USING btree ("studentNumber");

ALTER TABLE ONLY public."ActivityLog"
    ADD CONSTRAINT "ActivityLog_userId_fkey" FOREIGN KEY ("userId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE SET NULL;

ALTER TABLE ONLY public."Appointment"
    ADD CONSTRAINT "Appointment_counsellorId_fkey" FOREIGN KEY ("counsellorId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Appointment"
    ADD CONSTRAINT "Appointment_studentId_fkey" FOREIGN KEY ("studentId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Availability"
    ADD CONSTRAINT "Availability_counsellorId_fkey" FOREIGN KEY ("counsellorId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."ChatMessage"
    ADD CONSTRAINT "ChatMessage_sessionId_fkey" FOREIGN KEY ("sessionId") REFERENCES public."ChatSession"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."ChatSession"
    ADD CONSTRAINT "ChatSession_userId_fkey" FOREIGN KEY ("userId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Conversation"
    ADD CONSTRAINT "Conversation_counsellorId_fkey" FOREIGN KEY ("counsellorId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Conversation"
    ADD CONSTRAINT "Conversation_studentId_fkey" FOREIGN KEY ("studentId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."CounsellorProfile"
    ADD CONSTRAINT "CounsellorProfile_userId_fkey" FOREIGN KEY ("userId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Favourite"
    ADD CONSTRAINT "Favourite_resourceId_fkey" FOREIGN KEY ("resourceId") REFERENCES public."Resource"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Favourite"
    ADD CONSTRAINT "Favourite_userId_fkey" FOREIGN KEY ("userId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Message"
    ADD CONSTRAINT "Message_conversationId_fkey" FOREIGN KEY ("conversationId") REFERENCES public."Conversation"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Message"
    ADD CONSTRAINT "Message_senderId_fkey" FOREIGN KEY ("senderId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."MoodEntry"
    ADD CONSTRAINT "MoodEntry_userId_fkey" FOREIGN KEY ("userId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Reply"
    ADD CONSTRAINT "Reply_authorId_fkey" FOREIGN KEY ("authorId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Reply"
    ADD CONSTRAINT "Reply_threadId_fkey" FOREIGN KEY ("threadId") REFERENCES public."Thread"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Report"
    ADD CONSTRAINT "Report_replyId_fkey" FOREIGN KEY ("replyId") REFERENCES public."Reply"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Report"
    ADD CONSTRAINT "Report_reporterId_fkey" FOREIGN KEY ("reporterId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Report"
    ADD CONSTRAINT "Report_threadId_fkey" FOREIGN KEY ("threadId") REFERENCES public."Thread"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."ScreeningResult"
    ADD CONSTRAINT "ScreeningResult_userId_fkey" FOREIGN KEY ("userId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE SET NULL;

ALTER TABLE ONLY public."SessionNote"
    ADD CONSTRAINT "SessionNote_appointmentId_fkey" FOREIGN KEY ("appointmentId") REFERENCES public."Appointment"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."SessionNote"
    ADD CONSTRAINT "SessionNote_authorId_fkey" FOREIGN KEY ("authorId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."ThreadLike"
    ADD CONSTRAINT "ThreadLike_threadId_fkey" FOREIGN KEY ("threadId") REFERENCES public."Thread"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."ThreadLike"
    ADD CONSTRAINT "ThreadLike_userId_fkey" FOREIGN KEY ("userId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."Thread"
    ADD CONSTRAINT "Thread_authorId_fkey" FOREIGN KEY ("authorId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

ALTER TABLE ONLY public."TimeOff"
    ADD CONSTRAINT "TimeOff_counsellorId_fkey" FOREIGN KEY ("counsellorId") REFERENCES public."User"(id) ON UPDATE CASCADE ON DELETE CASCADE;

CREATE TYPE "public"."prompt_status" AS ENUM('candidate', 'active', 'archived');--> statement-breakpoint
CREATE TABLE "prompts" (
	"id" serial PRIMARY KEY NOT NULL,
	"agent" text NOT NULL,
	"version" integer NOT NULL,
	"body" text NOT NULL,
	"status" "prompt_status" DEFAULT 'candidate' NOT NULL,
	"author" text NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX "prompts_agent_version_unique" ON "prompts" USING btree ("agent","version");--> statement-breakpoint
CREATE UNIQUE INDEX "prompts_one_active_per_agent" ON "prompts" USING btree ("agent") WHERE "prompts"."status" = 'active';